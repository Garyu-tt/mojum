"""Classify recoverable SQLite contention for local journal commands."""

import sqlite3

from mojum_compat.noosphere import NoosphereError


def journal_is_locked(error):
    if isinstance(error, NoosphereError):
        error = error.__cause__
    code = getattr(error, "sqlite_errorcode", None)
    return (isinstance(error, sqlite3.OperationalError) and code is not None
            and (code & 0xff) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED))
