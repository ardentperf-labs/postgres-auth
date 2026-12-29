"""Validate the saved two-session trials and expose only measured rotations."""

# The call is the public API. The detail identifies its setup or retained object.
APIS = {
    "pq-open": ("pq.Open", ""),
    "pq-driver": ("pq.Driver.Open", ""),
    "pq-dial": ("pq.DialOpen", ""),
    "pq-sql": ("sql.Open", '"postgres"'),
    "pq-connector": ("pq.Connector.Connect", "pq.NewConnector"),
    "pq-opendb": ("sql.OpenDB", "pq.NewConnector"),
    "pq-config": ("pq.Connector.Connect", "pq.NewConfig + pq.NewConnectorConfig"),
    "pq-configdb": ("sql.OpenDB", "pq.NewConfig + pq.NewConnectorConfig"),
    "wire-connect": ("pgconn.Connect", ""),
    "wire-options": ("pgconn.ConnectWithOptions", ""),
    "wire-config": ("pgconn.ConnectConfig", "reuse pgconn.ParseConfig"),
    "pgx-connect": ("pgx.Connect", ""),
    "pgx-options": ("pgx.ConnectWithOptions", ""),
    "pgx-config": ("pgx.ConnectConfig", "reuse pgx.ParseConfig"),
    "pgx-pool": ("pgxpool.New", ""),
    "pgx-pool-config": ("pgxpool.NewWithConfig", "pgxpool.ParseConfig"),
    "pgx-sql": ("sql.Open", '"pgx"'),
    "pgx-sql-version": ("sql.Open", '"pgx/v5"'),
    "pgx-opendb": ("stdlib.OpenDB", "pgx.ParseConfig"),
    "pgx-get": ("sql.OpenDB", "stdlib.GetConnector"),
    "pgx-openconnector": ("sql.OpenDB", "stdlib.Driver.OpenConnector"),
    "pgx-register": ("sql.Open", "stdlib.RegisterConnConfig"),
    "pgx-from-pool": ("stdlib.OpenDBFromPool", "pgxpool.New"),
    "pgx-get-pool": ("sql.OpenDB", "stdlib.GetPoolConnector"),
    "pgx-driver": ("stdlib.Driver.Open", ""),
    "async-connect": ("asyncpg.connect", ""),
    "async-pool": ("asyncpg.create_pool", ""),
}
for lang in ("js", "ts"):
    APIS[f"{lang}-client"] = ("Client", "")
    APIS[f"{lang}-raw"] = ("Client", "")
    APIS[f"{lang}-pool"] = ("Pool", "")

# If a call consumes a prepared object, attribute its DSN to the API which
# accepted the raw string. Passing that string to the opening call may be invalid.
DSN_RECEIVER = {
    "pq-connector": "pq.NewConnector",
    "pq-opendb": "pq.NewConnector",
    "pq-config": "pq.NewConfig",
    "pq-configdb": "pq.NewConfig",
    "wire-config": "pgconn.ParseConfig",
    "pgx-config": "pgx.ParseConfig",
    "pgx-pool-config": "pgxpool.ParseConfig",
    "pgx-opendb": "pgx.ParseConfig",
    "pgx-get": "pgx.ParseConfig",
    "pgx-openconnector": "stdlib.Driver.OpenConnector",
    "pgx-register": "pgx.ParseConfig",
    "pgx-from-pool": "pgxpool.New",
    "pgx-get-pool": "pgxpool.New",
}
SQL = {
    "pgx-sql", "pgx-sql-version", "pgx-opendb", "pgx-get", "pgx-openconnector",
    "pgx-register", "pgx-from-pool", "pgx-get-pool",
}
POOLED = SQL | {
    "pq-sql", "pq-opendb", "pq-configdb", "pgx-pool", "pgx-pool-config",
    "async-pool", "js-pool", "ts-pool",
}
PGX_CACHED = {
    "pgx-config", "wire-config", "pgx-pool", "pgx-pool-config", "pgx-opendb",
    "pgx-get", "pgx-register", "pgx-from-pool", "pgx-get-pool",
}
PQ_CACHED = {"pq-connector", "pq-config", "pq-opendb", "pq-configdb"}
FIELDS = {
    "passfile": ("password", "password file"),
    "service-password": ("password", "service file"),
    "service-user": ("username", "service file"),
    "cert": ("cert", "PEM certificate and key"),
    "trust": ("trust", "PEM CA bundle"),
}
NODE = ("js-", "ts-")


def signature(r):
    return [r["mode"], r["field"], r["form"], r["result"], r.get("reason"),
            r.get("user"), r.get("serial"), r["postgres"]]


def forms(mode, field):
    """Expected independent coverage, including failed starts and trust controls."""
    result = {"env", "default"}
    service = field.startswith("service-")
    if mode.startswith(NODE):
        if field == "passfile" and not mode.endswith("-raw"):
            result.update(("object-env", "object-default"))
        if field in {"cert", "trust", "wrong-root"}:
            result.add("uri")
        if field in {"trust", "wrong-root"}:
            result.add("node-ca")
    elif mode.startswith("async-"):
        result.add("uri")
        if service or field == "passfile":
            result.update(("args", "args-uri"))
        if service:
            result.update(("env-uri", "service-uri-env-file", "args-uri-default"))
    else:
        result.update(("uri", "keywords"))
        if service:
            result.update(("uri-servicefile", "keywords-servicefile"))
    return result


def expected(mode, field, form):
    service = field.startswith("service-")
    if mode.startswith("pq-") and form.endswith("-servicefile"):
        return "initial-error", "service file"
    if mode.startswith("async-") and service and form in {"default", "env", "args", "env-uri"}:
        return "initial-error", "password authentication failed"
    if mode.startswith(NODE) and field != "passfile" and form in {"env", "default"}:
        if service:
            return "initial-error", "password must be a string"
        if field == "cert":
            return "initial-error", "requires a valid client certificate"
        return "initial-error", "self-signed certificate"
    if field == "wrong-root" or (field == "trust" and (mode in PGX_CACHED or form == "node-ca")):
        if mode.startswith(NODE):
            return "second-error", "unable to verify the first certificate"
        if mode.startswith("async-"):
            return "second-error", "certificate verify failed"
        return "second-error", "unknown authority"
    if mode in PGX_CACHED or (mode in PQ_CACHED and service):
        if field == "service-user":
            return "old-user", None
        if field != "cert":
            return "second-error", "password authentication failed"
    return "fresh", None


def validate(records):
    pending = {(mode, field, form) for mode in APIS for field in (*FIELDS, "wrong-root")
               for form in forms(mode, field)}
    for record in records:
        mode, field, form, result, reason, user, serial, version = signature(record)
        key = mode, field, form
        assert key in pending, ("unexpected or repeated trial", key)
        pending.remove(key)
        assert version == "19.0", record
        assert (result, reason) == expected(*key), record
        columns = {"mode", "field", "form", "result", "postgres"}
        if result != "initial-error":
            columns.add("first")
            assert type(record["first"]) is int and record["first"] > 0, record
        if reason:
            columns.add("reason")
        else:
            columns.update(("second", "serial", "user"))
            assert type(record["second"]) is int and record["second"] > 0, record
            assert record["first"] != record["second"], record
            identity = ("app", None)
            if field == "service-user" and result == "fresh":
                identity = ("next_app", None)
            if field in ("cert", "trust"):
                identity = ("reader", 202 if field == "cert" else 101)
            assert (user, serial) == identity, record
        assert set(record) == columns, record
    assert not pending, ("missing trials", sorted(pending)[:3])


def group(mode):
    if mode in SQL or mode == "pgx-driver":
        return "pgxsql"
    prefix = mode.split("-")[0]
    return {"js": "node", "wire": "pgx"}.get(prefix, prefix)


def inputs(mode, form):
    if mode.startswith(NODE):
        if form.startswith("object-"):
            return "implicit", "empty options"
        if mode.endswith("-raw"):
            return "url", "URI"
        return "object", "{connectionString}"
    if form in ("env", "default"):
        return "implicit", "no DSN" if mode.startswith("async-") else "empty DSN"
    if form.startswith("args"):
        return "single", "arguments" if form == "args" else "URI + arguments"
    if form.startswith("keywords"):
        return "keyword", "keyword DSN"
    return "url", "URI"


def lookup(field, form, call):
    """Channel and settings for the rotating field, excluding unrelated TLS options."""
    function = f"func: {call}()"
    if field.startswith("service-"):
        location = "$HOME/.pg_service.conf"
        channel = f"file: {location}"
        selector = "service=rotation"
        if form == "env":
            channel = "env: $PGSERVICEFILE"
            selector = "PGSERVICE=rotation\nPGSERVICEFILE=current.ini"
            location = "current.ini"
        elif form == "default":
            selector = "PGSERVICE=rotation"
        elif form == "service-uri-env-file":
            channel = "env: $PGSERVICEFILE"
            selector += "\nPGSERVICEFILE=current.ini"
            location = "current.ini"
        elif form.endswith("-servicefile"):
            channel = function
            location = "current.ini"
            selector += ("&" if form.startswith("uri") else " ") + "servicefile=current.ini"
        elif form.startswith("args"):
            selector = 'service="rotation"'
            if form == "args-uri":
                channel = function
                selector += ', servicefile="current.ini"'
                location = "current.ini"
        return channel, f"{selector}\n{location}\n[rotation]\nuser=app\npassword=VALUE"
    if field == "passfile":
        if form.endswith("default"):
            return "file: $HOME/.pgpass", "$HOME/.pgpass"
        if form.endswith("env"):
            return "env: $PGPASSFILE", "PGPASSFILE=current.pass"
        if form.startswith("args"):
            return function, 'passfile="current.pass"'
        return function, "passfile=current.pass"
    if form == "node-ca":
        return "env: $NODE_EXTRA_CA_CERTS", "NODE_EXTRA_CA_CERTS=root.crt"
    if form == "env":
        if field == "cert":
            return "env: $PGSSLCERT", "PGSSLCERT=client.crt\nPGSSLKEY=client.key"
        return "env: $PGSSLROOTCERT", "PGSSLROOTCERT=root.crt"
    if form == "default":
        if field == "cert":
            cert = "$HOME/.postgresql/postgresql.crt"
            return f"file: {cert}", cert + "\n$HOME/.postgresql/postgresql.key"
        return "file: $HOME/.postgresql/root.crt", "$HOME/.postgresql/root.crt"
    if field == "cert":
        separator = " " if form == "keywords" else "&"
        return function, f"sslcert=client.crt{separator}sslkey=client.key"
    return function, "sslrootcert=root.crt"


def rows(records):
    validate(records)
    for r in records:
        mode, field, form = r["mode"], r["field"], r["form"]
        if field == "wrong-root" or r["result"] == "initial-error":
            continue
        method, credential = FIELDS[field]
        call, setup = APIS[mode]
        kind, source = inputs(mode, form)
        receiver = DSN_RECEIVER.get(mode, call)
        channel, setting = lookup(field, form, receiver)
        parts = [setup, source]
        if receiver != call or not channel.startswith("func:"):
            parts.insert(0, call)
        if form == "args-uri-default":
            parts.append("default service file")
        if form.endswith("-servicefile"):
            parts.append("explicit servicefile")
        result = r["result"]
        if result == "second-error":
            result = "untrusted" if method == "trust" else "rejected"
        elif result == "old-user":
            result = "oldUser"
        note = {
            "username": "The new connection used the replacement username.",
            "password": "The new connection authenticated after the old password stopped working.",
            "cert": "The new connection presented the replacement certificate.",
            "trust": "The new connection trusted the replacement CA. The old CA alone failed.",
        }[method]
        if result == "oldUser":
            note = "Both users were valid. The new connection still used the original username."
        elif result == "rejected":
            note = "The new password worked in the control, but the next connection failed authentication."
        elif result == "untrusted":
            note = "The next connection rejected the server certificate after the CA file changed."
            if form == "node-ca":
                note = "Node trusted the original CA at startup but rejected the replacement on reconnect."
        yield dict(
            id=f"lookup-async-{mode}-{form}-{field}",
            group=group(mode),
            connection="pooled" if mode in POOLED else "direct",
            method=method,
            result=result,
            delivery="reference",
            call=call,
            inputType=kind,
            channel=channel,
            detail=", ".join(part for part in parts if part),
            credential=credential,
            setting=setting,
            note=note,
        )
