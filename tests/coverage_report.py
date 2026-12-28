"""Describe available measurements and open questions independently of publication."""

import sys
from collections import defaultdict

from publication import APPLICATION, FIELDS, REPEATS, configuration


def reload_boundary(group, mode):
    if mode == "direct":
        return (
            "new data source, pooling off"
            if group in ("net", "fs", "vb")
            else "next direct call"
        )
    return {
        "sqlx": "set_connect_options",
        "pgx": "BeforeConnect",
        "lisp": "new TLS context",
        "net": "new data source",
        "fs": "new data source",
        "vb": "new data source",
    }.get(group, "new pool")


def coverage(rows, groups, findings, *, verbose, live=()):
    """Report unanswered questions. A missing route can never decide a verdict."""

    output = sys.stdout if verbose else sys.stderr
    trials = defaultdict(list)
    equivalent = defaultdict(list)
    pools, examples = set(), set()
    by_mode = defaultdict(list)
    modes = {row["id"]: row["connection"] for row in rows}
    for row in rows:
        group, mode = row["group"], row["connection"]
        cfg = configuration(row)
        trials[group, mode, cfg].append(row)
        by_mode[group, mode, row["method"]].append(row)
        if mode == "pooled":
            pools.add(group)
            if row["placement"] == "matrix" and row["action"] in APPLICATION:
                examples.add(group)
        if row["placement"] == "review":
            print(f'Awaiting review: {row["id"]} ({row["replay"]})', file=output)
        sign = (
            group,
            mode,
            row["method"],
            cfg,
            row["call"],
            row["setting"],
            row["source"],
            row.get("mechanism")
            or row.get("catalogAction")
            or ("reference" if row["delivery"] == "reference" else "startup"),
        )
        equivalent[sign].append(row["id"])
    for group in sorted(groups.keys() - {row["group"] for row in rows}):
        print(f"{group} has no measurements for {', '.join(FIELDS)}", file=output)
    for group in sorted(pools - examples):
        print(f"No published application example for {group}", file=output)
    for keys in equivalent.values():
        if len(keys) > 1:
            print("Possible duplicate:", *keys, file=output)
    for key, retained in REPEATS.items():
        if key in modes:
            print(f"Repeat {key} consolidated with {retained}", file=output)
    # Summarize the four original questions per group and mode before
    # splitting into individual APIs. Never clear one API with another's proof.
    reloads = {(g, m, field) for g, m, field in live if field != "wrong-root"}
    if verbose:
        print(
            "\nFour fields per driver and mode. A new pool or data source leaves the old one unchanged."
        )
        for group, mode in sorted({(g, m) for g, m, _ in by_mode}):
            for field in FIELDS:
                key = (group, mode, field)
                fresh = [r["id"] for r in by_mode[key] if r["result"] == "fresh"]
                limits = [
                    f["scope"]
                    for f in findings
                    if f["kind"] == "limit"
                    and f["group"] == group
                    and f["field"] == field
                    and modes[f["id"]] == mode
                ]
                print(
                    "Routes",
                    group,
                    mode,
                    field,
                    "fresh:",
                    ", ".join(fresh) or "none",
                    "live:",
                    reload_boundary(group, mode) if key in reloads else "untested",
                    "limits:",
                    ", ".join(limits) or "none verified",
                )
        print(
            "\nIndividual configurations. Each entry lists placement, intervention and observation."
        )
        print(
            "Open means no tested update or verified API limit here. Some calls only accept a single field."
        )
    unresolved = 0
    for (group, mode, cfg), records in sorted(trials.items()):
        prefix = f"{group} · {groups[group][2]} · {mode} · {cfg}"
        missing, open_fields = [], []
        for field in FIELDS:
            checks = [r for r in records if r["method"] == field]
            if not checks:
                missing.append(field)
            verified = any(
                f["kind"] == "limit"
                and f["group"] == group
                and f["field"] == field
                and any(r["id"] == f["id"] for r in records)
                for f in findings
            )
            if not verified and not any(
                r["placement"] != "review" and r["result"] == "fresh" for r in checks
            ):
                open_fields.append(field)
            if verbose:
                print(
                    prefix,
                    field,
                    "measured",
                    len(checks),
                    "verified limitation" if verified else "",
                    " ".join(
                        f'{r["id"]} [{r["placement"]}, {r.get("mechanism",r["action"])}, '
                        f'{r["result"] if r["action"] != "unreplaced" else "inconclusive"}]'
                        for r in checks
                    )
                    or "untested",
                )
        if open_fields:
            unresolved += len(open_fields)
        if verbose and open_fields:
            print(
                prefix,
                "· open:",
                ", ".join(open_fields),
                "· untested:",
                ", ".join(missing) or "none",
                file=output,
            )
    if unresolved:
        print(
            f"{unresolved} interface and field combinations without a demonstrated update or verified limit across {len(trials)} configurations. Run docker buildx bake coverage to write coverage/credentials.txt.",
            file=output,
        )
