"""Run application credential probes through JVM and .NET language bindings."""

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
from harness import Suite

JARS = ROOT / "tests/java/lib"
JVM = {
    "kotlin": ("kotlinc", "Bindings.kt", "BindingsKt", "kotlin-stdlib"),
    "scala": ("scalac", "ScalaBindings.scala", "ScalaBindings", "scala-library"),
    "groovy": ("groovyc", "GroovyBindings.groovy", "GroovyBindings", "groovy-all"),
    "clojure": (None, "bindings.clj", "clojure.main", "clojure"),
}
DOTNET = {"fs": "FsharpBindings.fsproj", "vb": "VisualBasicBindings.vbproj"}


def main():
    suite = Suite(__file__)
    subprocess.run(["sha256sum", "--check", HERE / "sources.txt"], cwd=ROOT, check=True)
    with TemporaryDirectory() as temporary:
        build = Path(temporary)
        classes = build / "classes"
        classes.mkdir()
        jars = str(JARS / "*")
        subprocess.run(
            [
                "javac",
                "-cp",
                jars,
                "-d",
                classes,
                HERE / "Bridge.java",
                HERE.parent / "java/PoolProbe.java",
            ],
            check=True,
        )
        compile_classpath = os.pathsep.join(
            [str(classes), str(JARS / "HikariCP-7.0.2.jar")]
        )
        for group, (compiler, source, entry, runtime) in JVM.items():
            if compiler:
                subprocess.run(
                    [compiler, "-cp", compile_classpath, "-d", classes, HERE / source],
                    check=True,
                    env={"JAVA_HOME": "/usr/lib/jvm/default-java", **os.environ},
                )
            classpath = os.pathsep.join(
                [str(classes), jars, f"/usr/share/java/{runtime}.jar"]
            )
            cmd = ["java", "-Xmx192m", "-cp", classpath, entry]
            if not compiler:
                cmd += [HERE / source]
            setting = {
                "kotlin": "config.dataSource = Bridge.credentials(method)",
                "scala": "config.setDataSource(Bridge.credentials(method))",
                "groovy": "config.dataSource = Bridge.credentials(method)",
                "clojure": "(.setDataSource config (Bridge/credentials method))",
            }[group]
            for method in ("username", "password", "cert"):
                suite.test(
                    group,
                    method,
                    "HikariConfig.setDataSource",
                    setting,
                    "Hikari calls the injected DataSource to fetch credentials for a new physical connection.",
                    [*cmd, method],
                )
            update = {
                "kotlin": "pool.hikariConfigMXBean.setCredentials(Bridge.currentLogin())",
                "scala": "pool.getHikariConfigMXBean().setCredentials(Bridge.currentLogin())",
                "groovy": "pool.getHikariConfigMXBean().setCredentials(Bridge.currentLogin())",
                "clojure": "(.setCredentials (.getHikariConfigMXBean pool) (Bridge/currentLogin))",
            }[group]
            for method in ("username", "password"):
                suite.test(
                    group,
                    method,
                    "HikariConfigMXBean.setCredentials",
                    update,
                    "Omit both login fields from the JDBC URL. Call setCredentials on "
                    "the config at startup and on the running pool’s configuration "
                    "bean after the login changes.",
                    [*cmd, "update"],
                    mechanism="update",
                    source="Application update",
                    case_id=f"update-{group}-{method}",
                )
        for group, project in DOTNET.items():
            output = build / group
            subprocess.run(
                [
                    "dotnet",
                    "build",
                    HERE / project,
                    f"-p:BaseIntermediateOutputPath={output / 'obj'}/",
                    "-p:NuGetAudit=false",
                    "--output",
                    output,
                ],
                check=True,
            )
            cmd = ["dotnet", output / Path(project).with_suffix(".dll")]
            for method in ("username", "password", "cert"):
                cert = method == "cert"
                interface = (
                    "UseSslClientAuthenticationOptionsCallback"
                    if cert
                    else "UsePasswordProvider"
                )
                note = {
                    "username": "The password provider supplies passwords for the username fixed in the data source.",
                    "password": "Npgsql calls the password provider when the pool opens a new physical connection.",
                    "cert": "The TLS callback opens the replacement certificate and private key for the new physical connection.",
                }[method]
                suite.test(
                    group,
                    method,
                    interface,
                    "builder." + interface + "(…)",
                    note,
                    [*cmd, method],
                    delivery="value",
                    mechanism="password-only" if method == "username" else "callback",
                    expect="oldUser" if method == "username" else "fresh",
                )
        suite.finish()


if __name__ == "__main__":
    main()
