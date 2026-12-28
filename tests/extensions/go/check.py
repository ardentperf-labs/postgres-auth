import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from harness import Suite

exe = here / "bin/provider"
subprocess.run(
    ["go", "build", "-o", exe, here / "provider.go"],
    cwd=here.parents[1] / "go",
    check=True,
)
suite = Suite(__file__)
for group, hook, setting, note in [
    (
        "pgx",
        "Config.BeforeConnect",
        "cfg.BeforeConnect = refresh",
        "In refresh, parse a new pgx config with the current login or TLS settings. Assign it to *c before the pool connects.",
    ),
    (
        "pgxsql",
        "stdlib.OptionBeforeConnect",
        "db := stdlib.OpenDB(*cfg, stdlib.OptionBeforeConnect(refresh))",
        "The pgx adapter runs refresh before each physical login. Replace the supplied config with a freshly parsed one.",
    ),
    (
        "pq",
        "driver.Connector.Connect",
        "db := sql.OpenDB(connector{})",
        "Implement Connect on the connector. Build a pq.NewConnector from current settings and call its Connect method.",
    ),
]:
    for method in ("password", "username", "cert"):
        suite.test(
            group,
            method,
            hook,
            setting,
            note,
            [exe, group, method],
            generations=group != "pq",
        )
suite.finish()
