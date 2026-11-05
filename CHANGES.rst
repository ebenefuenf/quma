===============
quma Changelog
===============

Unreleased
----------

- The extras ``mysqlclient``, ``asyncmy`` and ``aiosqlite`` require the oldest
  versions quma works with: 2.2, 0.2.17 and 0.22. Older ones fail on connecting
  (mysqlclient, aiosqlite) or in streams (asyncmy). The docs now install drivers
  through the extras.
- With mysqlclient and asyncmy, a new connection raises ``APIError`` if the driver
  doesn't pass values through quma's escaping, for example after a driver release
  changed how it escapes. The values would otherwise go unprotected without any
  sign.
- With ``placeholders='native'`` on PostgreSQL, a driver placeholder directly after
  ``E``, like ``E%(value)s``, raises ``PlaceholderError``, as ``E:value`` does in the
  default mode. A backslash in the value could end the string and run the rest as
  SQL.
- **Breaking:** ``cur.transaction`` is a method now, so it hides a SQL directory
  or a script in the root called ``transaction``. quma warns when it registers a
  name that is taken on the cursor like this, and ``db.transaction.script(cur)``
  still reaches it. See "Names that are taken".
- A SQL directory or script named like an attribute that only some drivers'
  cursors have, like ``copy``, ``stream``, ``name`` or ``index``, works with every
  driver. It used to be hidden on those drivers only.
- Without ``cache=True``, a script shadowed by a method of its namespace class is
  available as ``_name`` too. It only was with ``cache=True``, so it could work in
  production and fail in development.
- With asyncmy, ``init_command`` no longer replaces the ``SET NAMES`` quma sends
  first, which made MySQL refuse to compare a value in a hex literal to a quoted
  string. The command still runs, afterwards.
- A MySQL charset that Python has no codec for raises ``ConnectionError`` while
  connecting, instead of a builtin ``LookupError`` on each statement. After
  ``SET NAMES`` it raises ``DataError``.
- With mysqlclient and ``charset='cp932'``, ``bytes`` with one of the 5 bytes that
  Python accepts and the servers refuse are sent as binary. They failed with error
  1300 if they also held a backslash byte.
- JSON that a charset garbled raises ``DataError`` instead of ``JSONDecodeError``,
  like ``¥`` under ``client_encoding=SJIS``. MySQL's errors 1300, for a value
  invalid in its charset, and 1267, 1270 and 1271, for collations that can't be
  compared, raise ``DataError`` and ``ProgrammingError`` instead of plain
  ``DatabaseError``.
- A statement and parameters that don't fit together raise ``ProgrammingError``
  with every driver. psycopg2, mysqlclient and asyncmy raised builtin ``KeyError``,
  ``IndexError``, ``TypeError`` or ``ValueError``. A missing ``:name`` raises the
  new ``MissingParameter``, also with psycopg and SQLite. It's a
  ``ProgrammingError`` and still a ``KeyError``, so code that catches that keeps
  working.
- With aiosqlite, ``many().get()`` without a size works. It raised
  ``AttributeError``, because the driver's cursor didn't exist yet.
- With aiosqlite, a failed connection waits for its thread. The thread could
  raise ``RuntimeError: Event loop is closed`` if the event loop closed first.
- psycopg's own ``cur.stream()`` and ``cur.copy()`` can't hang anymore. Between
  rows the driver holds the connection's lock, so closing the cursor, committing
  or returning the connection while an iterator was kept waited forever, and took
  the pool slot with it. In sync code a query did too. Other statements on the
  connection now raise ``APIError``, closing the cursor or returning its
  connection ends the stream or copy, and using it afterwards raises
  ``APIError``. Both also raise quma's exceptions now.
- A persistent connection in ``Database`` recovers after it was lost: the
  failed statement raises ``ConnectionLost``, and the next cursor opens a new
  connection. It kept the dead one for good, unless ``pessimistic=True``. A
  persistent database that was closed raises ``APIError`` instead of opening a
  new connection for a cursor created earlier.
- ``Database.close()`` no longer raises the driver's error if mysqlclient's
  connection is already gone.
- A lost connection raises ``ConnectionLost`` in more places: a transaction block
  on a lost connection, which raised ``APIError`` on PostgreSQL, the next
  statement after a loss on psycopg2, which raised ``DatabaseError``, and a closed
  SQLite connection, which raised ``ProgrammingError``, or a builtin ``ValueError``
  with aiosqlite. Closing a cursor on a lost connection no longer raises and hides
  the exception that left the block.
- Opening a cursor that is already open raises ``APIError``, with every way to
  open one. It used to check out a second connection and lose the first, so a
  pool ran out of slots. ``AsyncCursor`` only refused this in ``async with``.
- A cursor without an open connection says so: anything that needs one raises
  ``APIError`` with every driver, also on a carried cursor after its block. It
  used to raise whatever the driver made of it, from ``ProgrammingError`` to a
  builtin ``TypeError`` or ``AttributeError``.
- With mysqlclient, ``cur.mogrify()`` binds the values it gets. It returned the
  statement run last, and failed without one.
- ``echo=True`` no longer replaces the error of a failed statement with its own.
- With psycopg2, a connection that starts with
  ``standard_conforming_strings = off`` raises ``APIError`` for statements with
  values after the session turns the setting on. psycopg2 no longer escaped
  values correctly then, and they could run as SQL.
- With mysqlclient, a ``set`` value can't run as SQL anymore. The driver quoted
  it with backslashes even under ``NO_BACKSLASH_ESCAPES``, so a value could end
  its string. quma now quotes it like a string.
- With mysqlclient, a ``bytes`` value could run as SQL under a charset in which
  a backslash can be part of a character: under ``big5`` with libmariadb, under
  ``gb18030`` with libmysqlclient too. quma now doubles quotes in non-ASCII values
  and sends those with a backslash as a hex literal, which takes up twice their
  size against ``max_allowed_packet``. Bytes that aren't valid in the connection's
  charset are sent as binary.
- A value a driver can't send raises ``DataError`` instead of a Python error: text
  the connection's charset can't hold, a result it can't decode, too large an
  integer on SQLite and NUL on psycopg2.
- **Breaking:** mysqlclient no longer stores a Python ``repr()`` as if it were
  data. A value whose only text is its ``repr()``, like a ``dict``, a ``range`` or
  a plain object, raises ``ProgrammingError``, as it does with the other drivers.
  A ``bytearray``, ``memoryview`` or ``array`` is stored as its bytes, a
  ``frozenset`` works like a ``set``, a subclass of ``int``, ``float`` or
  ``Decimal`` is sent as a number. A type with a text of its own, like ``UUID`` or
  ``PurePath``, is still stored as that text. asyncmy treats values the same.
- Script names can't leave their SQL directory: without ``cache=True``,
  ``getattr(db.users, '../../other/script')`` or an absolute path read that
  file, and ran a ``.msql`` file as a template, so an application that passed
  an untrusted name could run code. A name with a path separator or a NUL
  character now raises ``AttributeError``.
- **Breaking:** scripts and ``cursor.query()`` use ``:name`` placeholders
  with every driver, and a ``%`` in them is a plain percent sign. quma
  converts them to the driver's style, after rendering templates. This
  fixes scripts with a literal ``%``, like ``LIKE 'A%'``, failing on
  psycopg2, psycopg and mysqlclient. A script with ``%(name)s`` or
  ``%%`` raises the new ``PlaceholderError``, and so does SQL in which a
  session setting quma can't see could move the end of a string, like
  PostgreSQL's ``standard_conforming_strings`` or MySQL's
  ``NO_BACKSLASH_ESCAPES``, SQL with a PostgreSQL placeholder whose value
  would become part of an ``E'...'`` string, and SQL with placeholders and a
  versioned comment like ``/*!80000 ... */``. Positional parameters raise
  ``TypeError``.
  To keep the old behavior, create ``Database`` or
  ``AsyncDatabase`` with ``placeholders='native'``: the SQL then reaches
  the driver unchanged, as before. Use it also with servers other than
  PostgreSQL, MySQL, MariaDB and SQLite, like CockroachDB or TiDB.
  ``cur.execute()`` and ``db.execute()`` pass the SQL unchanged in both
  modes. See "Passing Parameters".
- Add an async API for asyncio applications: ``AsyncDatabase``,
  ``AsyncCursor`` and ``AsyncQuery``, with psycopg 3 (``psycopg://`` and
  ``psycopg+pool://``) and, for MySQL and MariaDB, asyncmy
  (``asyncmy://`` and ``asyncmy+pool://``, extra ``asyncmy``). Calls that
  talk to the database are awaited;
  SQL directories, namespaces, templates, rows and mapping work as in
  sync code. See the new docs page "Async", which also shows how to use
  it with Starlette, FastAPI and Litestar.
- The async API supports SQLite with aiosqlite (``aiosqlite://`` and
  ``aiosqlite+pool://``, extra ``aiosqlite``). See "SQLite" in "Async".
- ``quma`` exports ``Cursor``, ``AsyncDatabase``, ``AsyncCursor`` and
  ``connect_async()``.
- **Breaking:** ``Query.stream()`` replaces ``unbunch()``. It lets the
  server send a result in batches while the loop runs, with a server-side
  cursor on PostgreSQL and an unbuffered cursor on MySQL and MariaDB, so
  a large result needs the memory of one batch only. ``unbunch()`` loaded
  the whole result when the query ran, although the docs claimed it
  avoided that. A stream has limits, see "Streaming large results": code
  that can't meet them uses ``many()``, which still loads the result.
- **Breaking:** quma raises its own exceptions instead of the driver's, so
  the same failure raises the same exception with every driver:
  ``quma.UniqueViolation``, ``ForeignKeyViolation``, ``NotNullViolation``,
  ``CheckViolation`` and ``ExclusionViolation`` under ``IntegrityError``, and
  ``DataError``, ``ProgrammingError``, ``RaisedError``,
  ``TransactionConflict`` and ``ConnectionLost``, all under
  ``DatabaseError``. Before, for example, a CHECK violation was an
  ``IntegrityError`` on PostgreSQL and an ``OperationalError`` on MySQL. So
  ``except psycopg2.IntegrityError`` no longer catches a failing statement.
  The exceptions hold ``code``, ``constraint`` and ``script``, and the
  driver's exception is their ``__cause__``, for example
  ``e.__cause__.diag``. ``ConnectionError`` is now a ``DatabaseError`` and
  also covers an invalid connection option. ``FetchError`` and
  ``OperationalError`` are gone. See "Handling errors".
- A list, tuple or set after ``IN`` or ``NOT IN``, like ``WHERE id IN :ids``,
  works with every driver: quma sends one placeholder per element. Before,
  it depended on the driver and failed on psycopg and SQLite. An empty list
  raises ``ValueError``. A list anywhere else still goes to the
  driver, so ``= ANY(:ids)`` works as before on PostgreSQL. See "Lists" in
  "Passing Parameters".
- ``cur.transaction()`` runs a block atomically: it commits at the end of
  the block and rolls back if an exception leaves it. Nested blocks use
  savepoints and undo only their own work. It works the same with every
  driver, sync and async. A block refuses to start while a transaction is
  open that no block started, and ``commit()`` and ``rollback()`` raise
  inside a block. See "Transaction blocks". A SQL directory named
  ``transaction`` can't be reached through a cursor anymore, use
  ``db.transaction.script(cur)``.
- ``Database(..., autocommit=True)`` makes all cursors of a database run in
  autocommit, so only transaction blocks open transactions.
- quma logs every statement to the ``quma`` logger at level ``DEBUG``: the
  script's name like ``users/by_name``, the duration, the rowcount and the
  SQL, without bound values. ``on_execute`` on ``Database`` and
  ``AsyncDatabase`` calls a plain function with an ``Execution`` after every
  statement, also failed ones, for metrics, tracing or finding slow scripts.
  ``echo`` still prints to stdout. See "Logging and hooks".
- **Breaking:** a connection pool's ``timeout`` defaults to 30 seconds. Before, a
  request waited forever for a free connection. It now gets ``TimeoutError``. To
  keep the old behavior, pass ``timeout=None``.
- **Breaking:** rows work the same with every driver: by index and by key, and also by
  attribute with ``changeling=True``, which now works on MySQL and MariaDB too.
  Before, a default row was a tuple on SQLite and MySQL, without access by key, and
  ``changeling`` was silently ignored on MySQL. Rows are now lists, so ``row == (1, 2)``
  is false on SQLite and MySQL, as it always was on PostgreSQL. The ``dict_cursor``
  option is gone: use ``query.all(dict)``, which works with every driver. On
  SQLite, setting an unknown attribute of a changeling row now raises ``KeyError``.
  See "Rows".
- ``db.pool_stats()`` returns a snapshot of the connection pool: connections open,
  idle and in use, requests waiting, how long they waited, and how many connections
  were opened and closed and why. See "Connection pool".
- Connection pools take ``max_waiting``: further requests get the new
  ``TooManyWaiting``, a subclass of ``TimeoutError``, instead of waiting.
- Connection pools take ``max_lifetime`` and ``max_idle``, in seconds and off
  by default: they replace connections past that age or unused for that long,
  when a connection is checked out or returned. With ``max_idle``, a pool
  reuses the most recently returned connection first. See "Connection pool".
- ``Database(..., on_connect=func)`` runs a function on every new connection, with
  the raw driver connection, and commits afterwards. Use it for setup that needs
  the connection, like registering types or ``SET``. ``AsyncDatabase`` also takes
  an async function. See "Setting up new connections".
- With ``contextcommit``, a cursor's ``with`` block now rolls back when it
  raises. Before, quma committed the statements that ran before the
  error. If the block raises to signal success, such as a redirect, call
  ``cur.commit()`` before raising.
- A cursor's ``with`` block returns its connection to the pool even if
  the commit at its end fails. If the rollback after an error fails, for
  example on a lost connection, the block's own exception is raised.
- Fix a cursor keeping its connection out of the pool when closing the
  driver cursor fails, for example when a later statement of a
  multi-statement MySQL query fails.
- Fix a pool losing a slot when opening a cursor fails on a connection
  the server has closed, for example without ``pessimistic=True``. A
  carrier no longer keeps that connection either.
- Fix threads waiting for a pool connection staying blocked when the
  pool discarded a broken connection, for example after a database
  restart. They woke only at the pool's timeout, or never without one.
  Like the async pool, the pool now limits its connections with a
  semaphore instead of a queue.
- Fix a pool losing a slot when enabling autocommit on an idle
  connection fails.
- Fix connections returned to a pool after ``Database.close()`` staying
  open in the closed pool. The pool now closes them.
- ``count()``, ``exists()`` and ``len()`` no longer re-execute a query
  that has already run. They count its fetched rows or use the row count
  of its run. Before, they ran it again, which repeated writes such as
  ``INSERT ... RETURNING`` and dropped its cached rows. Call ``run()`` to
  re-execute a query.
- Fix ``one()`` checking the row count of the cursor's latest query
  instead of its own. Once another query ran on the same cursor, it
  raised ``MultipleRowsError`` for a single row or returned the first of
  several rows.
- Fix ``cache=True`` running the script of a shadowed SQL directory
  instead of the masking one when both have a script of the same name.
- ``db.release(carrier)`` and ``cur.close()`` end the carrier. Before,
  its other cursors could still run queries on the connection that went
  back to the pool, and an object returned by ``db(carrier)`` and kept
  across the release opened new cursors on it, so two cursors shared a
  connection. Now those cursors can't run queries anymore, and
  ``db(carrier)`` opens new cursors on a new carrier.
- Fix closing a cursor of a released carrier returning the connection of
  a newer carrier for the same object to the pool.
- Fix threads opening cursors on one carrier at the same time each
  taking a connection. All but one kept theirs out of the pool for good.
  They now wait for the carrier's connection.
- A query that ran but hasn't fetched its rows now raises ``APIError``
  when it fetches after another statement ran on the same cursor. Before,
  it silently returned that statement's rows, for example after
  ``count()`` or ``exists()`` on PostgreSQL or MySQL, or when other
  statements ran between the batches of ``many().get()``.
- Fix an unknown attribute of a database without SQL directories raising
  ``KeyError`` instead of ``AttributeError``, which broke ``hasattr()``.

Version 0.4.0
-------------

Released on October 28th 2026

- Map rows to objects: ``one()``, ``first()``, ``all()``, ``unbunch()``
  and ``ManyResult.get()`` accept a target and return instances of it.
  Targets are classes, whose constructor parameters are filled from the
  columns of the same name, ``dict``, ``TypedDict``, classes with a
  ``from_row()`` classmethod, and resolvers returning the class per row.
  New exceptions ``MappingError`` and ``MissingColumnError``.

Version 0.3.0
-------------

Released on October 28th 2026

- The scheme of a database URL names the driver package:
  ``psycopg2://``, ``psycopg://`` (psycopg 3), ``mysqlclient://`` and
  ``sqlite3://``, each also with ``+pool``. The schemes
  ``postgresql://``, ``mysql://`` and ``sqlite://`` were removed.
- The extras ``postgres`` and ``mysql`` were renamed to ``psycopg2`` and
  ``mysqlclient``. ``psycopg`` installs psycopg 3.
- Add type annotations for the public API and ship them (``py.typed``).
  Namespaces, scripts and rows are dynamic and typed as ``Any``.
- ``Database()`` declares its own options as keyword arguments. All
  other keyword arguments are still passed on to the connection.
- Opening a cursor of a closed database raises ``APIError``.
- Fix ``Database.execute()`` keeping its connection checked out. With a
  pool every call used up a connection until the pool was exhausted.
- Fix closing a cursor twice returning its connection to the pool twice,
  for example ``cur.close()`` inside a ``with`` block as shown in the
  docs. Two later checkouts then shared the same connection.
- ``commit()`` and ``rollback()`` on a closed cursor raise ``APIError``
  instead of using a connection that may already be in use elsewhere.
- Fix a ``TypeError`` raised while rendering a template being reported
  as missing Mako.
- Fix ``autocommit=True`` being ignored when a connection pool reused a
  connection.
- Fix ``autocommit=True`` failing on PostgreSQL with ``persist=True`` and
  ``pessimistic=True``. The connection check no longer leaves its own
  transaction open.
- Fix a connection pool returning ``None`` instead of a connection when
  another thread took the last overflow slot at the same time.
- Fix a pool losing a slot for every connection that broke while in
  use, for example during a database restart. Once all slots were lost,
  checkouts timed out or waited forever. Returning a broken connection
  now discards it instead of raising, which also no longer hides the
  error that broke it behind psycopg2's ``InterfaceError``.
- Fix a pool with ``pessimistic=True`` losing a slot whenever a
  connection failed the check and reconnecting failed too, for example
  while the database server was down.
- Fix a pool with ``pessimistic=True`` failing to replace a MySQL
  connection that was already closed. The checkout raised and the pool
  lost the connection's slot.
- Fix ``pessimistic=True`` never replacing a closed psycopg2 connection,
  for example one that lost the server connection during a query. A
  persistent connection kept failing until the application restarted.
- Fix ``with db.cursor() as cur`` opening a second connection and never
  returning the first. The ``with`` block now uses the connection opened
  by the call, including its ``autocommit`` setting.
- Errors in a namespace's ``__init__.py`` are no longer hidden. quma
  used the default namespace instead when one of them was an
  ``AttributeError`` or ``FileNotFoundError``. A module without the
  expected class still gets the default namespace.
- Close a persistent connection that fails the ``pessimistic`` check
  before replacing it.
- ``Database.close()`` no longer raises ``APIError`` for connections that
  are neither persistent nor pooled, and can be called more than once.
- Add support for psycopg 3 with the ``psycopg://`` scheme.
- An unknown URL scheme raises ``ValueError`` listing the supported
  schemes instead of ``ModuleNotFoundError``.
- Add support for Python 3.14 and 3.15.
- Remove support for Python 3.10.
- Remove support for PyPy.


Version 0.2.2
-------------

Released on September 18th 2026

- Fix release of carriers that never obtained a connection.


Version 0.2.1
-------------

Released on October 28th 2025

- Set autocommit only to True if the passed argument is a boolean.


Version 0.2.0
-------------

Released on October 28th 2025

- Add support for Python 3.13.
- Remove support for Python and PyPy <3.10.


Version 0.1.1
-------------

Released on May 6th 2025

- Bugfix release: Ignore ``__pycache__`` directories when loading
  namespaces.

Version 0.1.0
-------------

Released on August 16th 2020

- Raise ``quma.ConnectionError`` when a connection fails.


Version 0.1.0b4
---------------

Released on October 10th 2019

- Bugfix release: When carrier and pool were used together the pool
  was not cleaned up properly.


Version 0.1.0b3
---------------

Released on October 9th 2019

- Revised tests. They where failing in CI with 0.1.0b2 as Travis uses
  MySQL 5 and prepared statements obvisually doesn't work with MySQLdb
  and this server version.


Version 0.1.0b2
---------------

Released on October 8th 2019

- You can now use original connection parameters of the DB API adapter
  which will be passed to the adapters ``connect`` function.

  Example:

  ``db = Database('mysql://...', sqldir, charset='utf8')``

  will result in

  ``MySQLdb.connect(host='...', db='...', charset='utf8')``

  Where ``charset`` is part of MySQLdb's API and not part of quma's.
- Objects which are passed as carrier are not altered anymore. Previously
  carriers had been added an attribute called ``__quma_conn__``.
- Mako templates are now set up using mako's ``TemplateLookup`` which
  is initialized with the sql directories.
- Add method ``.query()`` to ``Cursor``.
- Add "prepared statements" section to docs.

Version 0.1.0b1
---------------

Released on January 27th 2019

- Rename ``Database`` parameter ``show`` to ``echo``.
- When ``echo`` is set to ``True`` *PostgreSQL* and *MySQL/MariaDB*
  connections now print the query after argument binding which means
  placholders are replaced with parameter values.

Version 0.1.0a5
---------------

Released on November 16th 2018

- Fix ``query.exists()``: Return DBAPI's ``rowcount`` if available.

Version 0.1.0a4
---------------

Released on October 19th 2018

- Make the cursor as first parameter of public custom namespace methods
  mandatory. Automatically pass it when the method is called via the
  *cur* api.
- Fix ``query.count()``/``len(query)``: Return DBAPI's ``rowcount`` if
  available. Don't fetch the result when these methods are called anymore.
  Calls of count have overwritten the value of ``rowcount`` and set it
  to ``-1``.

Version 0.1.0a3
---------------

Released on October 10th 2018

- Change method calling style from ``cur.namespace.query.first()`` to
  ``cur.namespace.query().first()``.
- Rename ``quma.query.Query`` to ``quma.script.Script``.
- Rename ``MultipleRecordsError`` to ``MultipleRowsError``.
- Introduce the new ``quma.query.Query`` class. An instance is now returned
  from a script object call.
- Add ``.all()`` method to ``Query``.
- Add ``.exists()`` method to ``Query``.
- Execute queries lazily.
- Cache query results.
- Support truth value testing of query objects.
- Enable access to members of the underlying cursor in the ``Query`` class.
- Introduce the ``key`` parameter of ``value()``.
- Support accessing the result of query objects by index ``cur.namespace.query()[0]``.
- Add ``.unbunch()`` method to ``Query``.

Version 0.1.0a2
---------------

Released on October 2nd 2018

- Shadow changeling superclass members
  (`see <https://quma.readthedocs.io/en/latest/changeling.html>`_)

Version 0.1.0a1
---------------

Released on October 1st 2018

First public alpha release.
