from pathlib import Path
import os, ssl, socket
from urllib.parse import quote
from unittest.mock import patch
import pg8000, pg8000.native, pg8000.dbapi
import sqlalchemy as sq
import run

for fn in [pg8000.connect, pg8000.dbapi.connect, pg8000.native.Connection]:
    for kind in ["CANDIDATE", "KEYWORDS"]:

        class Stop(Exception):
            pass

        with patch.object(socket, "create_connection", side_effect=Stop) as connect:
            try:
                fn(os.environ[kind])
            except Stop:
                addr = connect.call_args.args[0]
                assert addr == ("localhost", 5432)
                print(
                    f"pg8000 {fn.__module__}.{fn.__name__} {kind}: unchanged address {addr}, first argument is user"
                )
            else:
                raise AssertionError()
with run.cluster() as pg:
    print("Postgres", pg, "SQLAlchemy", sq.__version__, "pg8000", pg8000.__version__)
    run.rotate("a", "password", run.long_password)
    run.control(passfile="pgpass")
    root = f"postgresql+pg8000://app@127.0.0.1:{run.port}/postgres"
    context = ssl.create_default_context(cafile="root.crt")
    control_url = (
        root.replace(
            "app@", "app:" + quote(Path("secret").read_text().strip(), safe="") + "@"
        )
        + "?application_name=pg8000_control"
    )
    with sq.create_engine(
        control_url, connect_args={"ssl_context": context}
    ).connect() as con:
        user, name = con.exec_driver_sql(
            "select current_user,current_setting('application_name')"
        ).one()
        assert (user, name) == ("app", "pg8000_control")
        print(
            "SQLAlchemy pg8000 URL + application_name, explicit TLS context:",
            user,
            name,
        )
    for query in [
        "passfile=pgpass",
        "service=rotation",
        "sslcert=client.crt&sslkey=client.key",
        "sslrootcert=root.crt",
        "ssl_context=root.crt",
    ]:
        try:
            options = (
                {} if query.startswith("ssl_context=") else {"ssl_context": context}
            )
            with sq.create_engine(root + "?" + query, connect_args=options).connect():
                raise AssertionError()
        except (TypeError, AttributeError) as exc:
            print("SQLAlchemy pg8000 URL", query, type(exc).__name__, str(exc))
