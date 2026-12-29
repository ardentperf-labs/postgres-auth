"""Describe the credential being replaced, independently of the surrounding DSN."""

import re

FORMS = {
    "keyword": ("keyword", "keyword DSN"),
    "uri": ("url", "PostgreSQL URI"),
    "fields": ("single", "individual fields"),
    "login": ("single", "login arguments"),
}
FILES = {
    "cert": (
        "PEM certificate and key",
        "sslcert",
        "client.crt",
        ".postgresql/postgresql.crt",
    ),
    "trust": ("PEM CA bundle", "sslrootcert", "root.crt", ".postgresql/root.crt"),
    "password": ("password file", "passfile", "pgpass", ".pgpass"),
}
SERVICE = {
    "file": ("$PGSERVICEFILE", "PGSERVICEFILE=pg_service.conf"),
    "home": ("~/.pg_service.conf", "HOME unset"),
    "env-home": ("$HOME/.pg_service.conf", "HOME set"),
    "sysconf": ("$PGSYSCONFDIR", "PGSYSCONFDIR=./"),
    "system": ("/etc/postgresql-common/pg_service.conf", "system directory"),
}


def signature(r):
    return [
        r.get(k)
        for k in (
            "fixture",
            "group",
            "connection",
            "fn",
            "form",
            "route",
            "method",
            "result",
            "wrong_root",
            "phase",
            "error",
        )
    ]


def rows(records):
    assert len(records) == 4243
    for r in records:
        fixture, g, mode, fn, form, route, field, result, control, phase, error = (
            signature(r)
        )
        if fn == "PG.connect" and (route == "nested" or route.startswith("service+")):
            assert (
                result == "inconclusive"
                and phase == "initial"
                and error == "RuntimeError"
            ), r
            continue
        assert result == "fresh" and (field != "trust" or control == "rejected"), r
        kind, label = FORMS[form]
        if form == "fields" and g == "ruby":
            kind, label = "object", "options hash"
        channel = f"func: {fn}()"
        detail = ""
        settings = []
        note = ""
        if "+" in route:
            selector, location = route.split("+")
            path, config = SERVICE[location]
            credential = "service file"
            if selector == "PGSERVICE":
                kind, channel = "implicit", "env: $PGSERVICE"
                detail = f"{fn}(), {label}, {path}"
                settings.append("PGSERVICE=rotation")
            else:
                detail = path
                settings.append("service=rotation")
                if selector == "user":
                    detail += ", fixed username"
                    settings.append("user=app")
            settings.extend(
                [
                    config if path.startswith("$PG") else path,
                    "[rotation]",
                    "user=app",
                    "password=VALUE",
                ]
            )
        else:
            credential, key, name, default = FILES[field]
            if route in (
                "environment",
                "env-home",
                "account-home",
                "system-ca",
                "system-dir",
            ):
                kind = "implicit"
                detail = f"{fn}(), {label}"
            if route in ("env-home", "account-home"):
                prefix = "$HOME/" if route == "env-home" else "~/"
                channel = "file: " + prefix + default
                settings.append(prefix + default)
                if field == "cert":
                    settings.append(prefix + ".postgresql/postgresql.key")
                if route == "account-home":
                    settings.insert(0, "HOME unset")
            elif route.startswith("system-"):
                var = "SSL_CERT_FILE" if route == "system-ca" else "SSL_CERT_DIR"
                channel = "env: $" + var
                settings.extend(
                    [
                        "sslrootcert=system",
                        var + ("=root.crt" if route == "system-ca" else "=trusted/"),
                    ]
                )
                if route == "system-dir":
                    credential = "hashed CA directory"
            elif route == "environment":
                var = "PG" + key.upper()
                channel = "env: $" + var
                settings.append(var + "=" + name)
                if field == "cert":
                    settings.append("PGSSLKEY=client.key")
            else:
                assert route in ("argument", "nested", "nested-user")
                detail = "explicit path"
                if route != "argument":
                    detail = "via service" + (
                        ", fixed username" if route == "nested-user" else ""
                    )
                    if route == "nested-user":
                        settings.append(
                            "user=" + ("app" if field == "password" else "reader")
                        )
                    settings.extend(
                        ["service=rotation", "PGSERVICEFILE=nested.conf", "[rotation]"]
                    )
                    credential = "service file → " + credential
                settings.append(key + "=" + name)
                if field == "cert":
                    settings.append("sslkey=client.key")
        if fn == "pg_pconnect":
            note = "Separate application_name values selected two persistent connection slots."
        if form == "login":
            note = "PQsetdbLogin received separate login arguments and a null password."
        slug = re.sub("[^a-z0-9]+", "-", fn.lower()).strip("-")
        yield dict(
            id=f"lookup-{g}-{mode}-{slug}-{form}-{route.replace('+', '-').lower()}-{field}",
            group={
                "AsyncConnection.connect": "psyasync",
                "AsyncConnectionPool": "psyasync",
                "SimpleConnectionPool": "psy2simple",
            }.get(fn, g),
            connection=mode,
            method=field,
            result=result,
            delivery="reference",
            call=fn,
            inputType=kind,
            channel=channel,
            detail=detail,
            credential=credential,
            setting="\n".join(settings),
            note=note,
        )
