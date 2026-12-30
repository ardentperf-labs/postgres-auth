"""Build isolated test variants using the checkout's pinned Docker stages."""

import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent


def script(name):
    return (here / (name + ".py")).read_text()


def build(stage, name, body):
    text = (
        Path("Dockerfile").read_text()
        + f"""
FROM {stage} AS probe
RUN mkdir /tmp/results
{body}
FROM scratch
COPY --from=probe /tmp/results/ /
"""
    )
    subprocess.run(
        [
            "docker",
            "buildx",
            "build",
            "--progress=plain",
            "--no-cache-filter",
            "probe",
            "--output",
            "type=local,dest=" + str(here / "data" / name),
            "-f",
            "-",
            ".",
        ],
        input=text,
        text=True,
        check=True,
    )


def ext(arm):
    assert arm in ("held", "returned")
    suites = "other bindings web java libpq python rust dotnet fixed go"
    patch = script("release") if arm == "returned" else ""
    build(
        "extensions-tests",
        arm,
        rf"""
ENV ARM={arm}
RUN --network=none <<'SH'
set -eu
cat >tests/extensions/measure.py <<'PY'

{script("measure")}
PY
sed -i 's/^from harness import Suite/from measure import Suite/' tests/extensions/*/check.py
sed -i '/^        handoff(\[/d;s/idle=None if tomcat else c3p0_idle(java, method),/idle=None,/' tests/extensions/java/check.py
sed -i 's/idle.check(method, env) if .* else None/None/' tests/extensions/other/check.py
sed -i 's/suite.finish(extra=existing_attempts())/suite.finish()/' tests/extensions/fixed/check.py
python - <<'PY'
{patch}
PY
SH
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g <<'SH'
set -eu
exec tini -s -- python - <<'PY'
import sys
sys.path.insert(0,'tests/extensions')
import check
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(3) as workers:
    list(workers.map(check.run,[check.ROOT/x for x in "{suites}".split()]))
PY
SH""",
    )


if __name__ == "__main__":
    ext(sys.argv[1])
