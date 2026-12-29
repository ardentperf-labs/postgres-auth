"""Keep service passwords distinct from a service selecting a password file."""

from input_lengths import check
from pq_lengths import check as pq


def verify(rows, limits, groups, clients):
    """Require a measured service password for every published driver and mode."""

    def key(row):
        group = row["group"]
        language, pool, *_ = groups[group]
        mode = row.get(
            "poolConfig", pool if row["connection"] == "pooled" else "Direct"
        )
        return language, clients[group]["driver"], mode

    required = {
        key(row)
        for row in rows
        if row["placement"] == "matrix"
        and row["method"] == "password"
        and row["credential"] == "service file"
    }
    service = {c["id"] for c in pq.cases() if c["form"].startswith("service-")}
    for part in ("driver", "managed", "bindings", "odbc"):
        for item in check.catalog(part):
            if item["form"].split("-")[-1] in ("service", "system"):
                service.add(item["id"])
    measured = {key(sample) for sample in limits if sample["id"] in service}
    missing = required - measured
    if missing:
        raise ValueError(
            f"Missing first-login service password measurements for {sorted(missing)}"
        )
