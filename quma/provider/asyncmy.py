try:
    import asyncmy
    from asyncmy.cursors import (
        Cursor,
        SSCursor,
    )
    from asyncmy.errors import Error
except ImportError as e:
    raise ImportError(
        "In order to use quma with asyncmy you need to install asyncmy"
    ) from e

from time import struct_time
from typing import Any

from .. import (
    conn,
    errors,
    exc,
    values,
)
from ..rows import (
    ChangelingRow,
    Row,
    column_index,
)


class Rows:
    row_class = Row
    _indexed = None
    _index = None

    def _converted(self: Any, rows):
        if self._indexed is not self.description:
            self._indexed = self.description
            self._index = column_index(self.description)
        return [self.row_class(row, self._index) for row in rows]

    async def fetchone(self: Any):
        row = await super().fetchone()
        return None if row is None else self._converted((row,))[0]

    async def fetchmany(self: Any, size=None):
        return self._converted(await super().fetchmany(size))

    async def fetchall(self: Any):
        return self._converted(await super().fetchall())


class RowCursor(Rows, Cursor):
    pass


class RowStreamCursor(Rows, SSCursor):
    pass


class ChangelingCursor(RowCursor):
    row_class = ChangelingRow


class ChangelingStreamCursor(RowStreamCursor):
    row_class = ChangelingRow


class EscapingConnection(asyncmy.Connection):
    def escape(self: Any, obj, mapping=None):
        obj = values.plain(obj, self._encoders if mapping is None else mapping)
        # asyncmy escapes bytes with backslashes, whatever the sql_mode.
        if isinstance(obj, bytes):
            return values.binary(obj).decode()
        if isinstance(obj, str) and not obj.isascii():
            raw = obj.encode(self._encoding)
            return values.quoted(raw, self._charset).decode(self._encoding)
        if isinstance(obj, (tuple, list)) and not isinstance(obj, struct_time):
            items = ",".join(self.escape(item, mapping) for item in obj)
            return f"({items})"
        return super().escape(obj, mapping)

    async def query(self: Any, sql, unbuffered=False):
        try:
            return await super().query(sql, unbuffered)
        except UnicodeDecodeError:
            # The rest of the result stays unread, and the next statement would
            # read it. Its packet numbers only catch that up to a wraparound.
            self.close()
            raise


class AsyncConnection(conn.AsyncConnection):
    dialect = "mysql"
    driver_error = Error

    def __init__(self, url, **kwargs):
        super().__init__(url, kwargs)
        self.hostname = self.url.hostname or "localhost"
        self.port = self.url.port or 3306
        if self.changeling:
            self.cursor_factory = ChangelingCursor
            self.stream_factory = ChangelingStreamCursor
        else:
            self.cursor_factory = RowCursor
            self.stream_factory = RowStreamCursor

    def stream_cursor(self, conn):
        return conn.cursor(self.stream_factory)

    def get_cursor_attr(self, cursor, key):
        if key in ("fetchall", "fetchmany"):

            async def fetch(*args, **kwargs):
                try:
                    rows = await getattr(cursor, key)(*args, **kwargs)
                except Error:
                    # The error ended an unbuffered result, but asyncmy
                    # compares its int flag to True and keeps waiting for
                    # rows, forever.
                    result = getattr(cursor.connection, "_result", None)
                    if result is not None:
                        result.unbuffered_active = False
                    raise
                # asyncmy returns a list after statements without a
                # result, mysqlclient an empty tuple.
                if cursor.description is None:
                    return ()
                return rows

            return fetch
        return getattr(cursor, key)

    async def create_conn(self, **kwargs):
        # A literal with a charset in front has the charset's default collation.
        # asyncmy's handshake asks for another one, which MySQL refuses to
        # compare it with, so a value in hex couldn't meet a quoted string.
        charset = kwargs.get("charset") or "utf8mb4"
        init_command = kwargs.pop("init_command", None)
        kwargs["init_command"] = f"SET NAMES {charset}"
        try:
            conn = EscapingConnection(
                database=self.database,
                user=self.username,
                password=self.password,
                host=self.hostname,
                port=self.port,
                cursor_cls=self.cursor_factory,
                **kwargs,
            )
            await conn.connect()
        except Error as e:
            raise errors.connection_error(e, self.dialect) from e
        except LookupError as e:
            raise errors.no_codec(e) from e
        await self._check_escaping(conn)
        if init_command:
            await self._init_command(conn, init_command)
        return await self.disable_autocommit(conn)

    async def _check_escaping(self, conn):
        cursor = conn.cursor()
        try:
            await cursor.execute(*values.ESCAPING_CHECK)
            raise values.skipped_escaping("asyncmy")
        except exc.ProgrammingError:
            await cursor.close()
        except BaseException:
            conn.close()
            raise

    async def _init_command(self, conn, command):
        try:
            await conn.query(command)
            await conn.commit()
        except Error as e:
            conn.close()
            raise errors.connection_error(e, self.dialect) from e
        except BaseException:
            conn.close()
            raise

    async def enable_autocommit_if(self, autocommit, conn):
        if autocommit:
            await conn.autocommit(True)
        return conn

    async def disable_autocommit(self, conn):
        await conn.autocommit(False)
        return conn

    async def close_conn(self, conn):
        # close() only drops the socket, the server would log an
        # aborted connection.
        await conn.ensure_closed()

    def mogrify(self, cursor, content, params):
        return cursor.mogrify(content, params)

    def in_autocommit(self, conn):
        return conn.get_autocommit()

    def in_transaction(self, conn):
        return bool(conn.get_transaction_status())

    async def _check(self, conn):
        try:
            await conn.ping(reconnect=False)
        except Error as e:
            raise exc.ConnectionLost(str(e)) from e
