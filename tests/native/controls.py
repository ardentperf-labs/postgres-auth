"""Independent login controls for the native probes."""

import psycopg
import run


def reject_password(user, previous):
    try:
        run.control(user, password=previous)
    except psycopg.OperationalError as error:
        assert "password authentication failed" in str(error), error
    else:
        raise AssertionError(f"{user} still accepts the original password")
