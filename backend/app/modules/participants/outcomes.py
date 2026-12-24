"""Classification of a failed assignment write (Spec 02 design, "Outcomes of a write").

A failure raised by the database server for a statement is a confirmed rollback of that
transaction. A broken connection, a timeout or a missing reply proves nothing, so it is
unknown. A generic commit exception is never read as a rollback.
"""

from sqlalchemy.exc import DBAPIError

# Connection exceptions (class 08) and server shutdown states end the connection, so the
# server cannot have answered the statement or the COMMIT that was in flight.
_CONNECTION_SQLSTATE_CLASS = "08"
_SHUTDOWN_SQLSTATES = frozenset({"57P01", "57P02", "57P03"})


def is_confirmed_rollback(error: DBAPIError) -> bool:
    sqlstate = getattr(error.orig, "sqlstate", None)
    if error.connection_invalidated or not sqlstate:
        return False
    return not (sqlstate.startswith(_CONNECTION_SQLSTATE_CLASS) or sqlstate in _SHUTDOWN_SQLSTATES)
