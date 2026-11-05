try:
    import MySQLdb
    from MySQLdb.connections import Connection as DriverConnection
    from MySQLdb.cursors import (
        Cursor,
        SSCursor,
    )
except ImportError as e:
    raise ImportError(
        "In order to use quma with MySQL you need to install mysqlclient"
    ) from e

import codecs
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

# ER_CANT_CHANGE_TX_CHARACTERISTICS
TRANSACTION_IN_PROGRESS = 1568
UNKNOWN_VARIABLE = 1193
SET_ACCESS_MODE = "SET @@{0} = @@{0}"


class Rows:
    row_class = Row
    _indexed = None
    _index = None

    def _fetch_row(self: Any, size=1):
        rows = super()._fetch_row(size)
        if self._indexed is not self.description:
            self._indexed = self.description
            self._index = column_index(self.description)
        return tuple(self.row_class(row, self._index) for row in rows)


class RowCursor(Rows, Cursor):
    pass


class RowStreamCursor(Rows, SSCursor):
    pass


class ChangelingCursor(RowCursor):
    row_class = ChangelingRow


class ChangelingStreamCursor(RowStreamCursor):
    row_class = ChangelingRow


class EscapingConnection(DriverConnection):
    def set_character_set(self, charset, collation=None):
        super().set_character_set(charset, collation)
        codecs.lookup(self.encoding)
        self._text_charset = charset

    def literal(self, o):
        o = values.plain(o, self.encoders)
        if isinstance(o, str) and not o.isascii():
            return values.quoted(o.encode(self.encoding), self._text_charset)
        if isinstance(o, bytes) and not o.isascii():
            if self._binary_prefix or not values.is_text(o, self.encoding):
                return values.binary(o)
            return values.quoted(o, self._text_charset)
        return super().literal(o)


class Connection(conn.Connection):
    dialect = "mysql"
    driver_error = MySQLdb.Error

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
        self._init_conn()

    def stream_cursor(self, conn):
        return conn.cursor(self.stream_factory)

    def create_conn(self, **kwargs):
        try:
            conn = EscapingConnection(
                db=self.database,
                user=self.username,
                passwd=self.password,
                host=self.hostname,
                port=self.port,
                cursorclass=self.cursor_factory,
                **kwargs,
            )
        except MySQLdb.Error as e:
            raise errors.connection_error(e, self.dialect) from e
        except LookupError as e:
            raise errors.no_codec(e) from e
        self._check_escaping(conn)
        return self.disable_autocommit(conn)

    def _check_escaping(self, conn):
        cursor = conn.cursor()
        try:
            cursor.execute(*values.ESCAPING_CHECK)
            raise values.skipped_escaping("mysqlclient")
        except exc.ProgrammingError:
            cursor.close()
        except BaseException:
            conn.close()
            raise

    def enable_autocommit_if(self, autocommit, conn):
        if autocommit:
            conn.autocommit(True)
        return conn

    def disable_autocommit(self, conn):
        conn.autocommit(False)
        return conn

    def mogrify(self, cursor, content, params):
        return cursor.mogrify(content, params)

    def in_autocommit(self, conn):
        return conn.get_autocommit()

    def in_transaction(self, conn):
        # mysqlclient doesn't expose the server's status. Setting the next
        # transaction's access mode fails in a transaction, and unlike the
        # alternatives it works on MySQL and MariaDB without privileges.
        # Setting it to its value keeps a read-only session read-only.
        cursor = conn.cursor()
        try:
            self._set_access_mode(cursor)
        except MySQLdb.Error as e:
            if e.args[0] == TRANSACTION_IN_PROGRESS:
                return True
            raise
        finally:
            cursor.close()
        return False

    def _set_access_mode(self, cursor):
        try:
            cursor.execute(SET_ACCESS_MODE.format("transaction_read_only"))
        except MySQLdb.Error as e:
            if e.args[0] != UNKNOWN_VARIABLE:
                raise
            # MariaDB before 11.1.
            cursor.execute(SET_ACCESS_MODE.format("tx_read_only"))

    def _check(self, conn):
        try:
            cur = conn.cursor()
            cur.execute("SELECT 1")
        except (MySQLdb.OperationalError, MySQLdb.InterfaceError) as e:
            raise exc.ConnectionLost(str(e)) from e
