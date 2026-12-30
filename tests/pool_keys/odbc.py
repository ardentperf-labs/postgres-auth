from run import build, script

build(
    "native-tests",
    "odbc",
    f"""
RUN --network=none <<'SH'
set -eu
python - <<'PY'
{script("cycle_driver")}
{script("odbc_trials")}
PY
SH""",
)
