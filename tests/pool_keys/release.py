# In the build container only, return A before asking the same object for B.
import subprocess
from pathlib import Path


def edit(file, old, new):
    path = Path("tests/extensions") / file
    src = path.read_text()
    assert old in src, (file, old)
    path.write_text(src.replace(old, new))


# Keep the pool in the outer stack, and release each checkout separately.
# Check the original dependency manifest before instrumenting its Java source.
subprocess.run(
    ["sha256sum", "--check", "tests/extensions/bindings/sources.txt"], check=True
)
edit(
    "bindings/check.py",
    '    subprocess.run(["sha256sum", "--check", HERE / "sources.txt"], cwd=ROOT, check=True)',
    "",
)
edit(
    "python/check.py",
    "        for second in (False, True):\n            with check_tls_failure(second):\n                c =",
    "        for second in (False, True):\n            with ExitStack() as leases, check_tls_failure(second):\n                c =",
)
edit("python/check.py", "stack.callback(pool.putconn", "leases.callback(pool.putconn")
edit("python/check.py", "return stack.enter_context(", "return leases.enter_context(")
edit(
    "python/check.py",
    "            with check_tls_failure(second):\n                query =",
    "            async with AsyncExitStack() as leases:\n                query =",
)
edit(
    "python/check.py",
    "conn = await stack.enter_async_context",
    "conn = await leases.enter_async_context",
)
edit(
    "java/PoolProbe.java",
    "try (var second = acquire(pool.source(), mode))",
    "first.close();\n            try (var second = acquire(pool.source(), mode))",
)
for f, marker, close in [
    ("Bindings.kt", "val second", "first.close()"),
    ("GroovyBindings.groovy", "def second", "first.close()"),
    ("ScalaBindings.scala", "val second", "first.close()"),
    ("bindings.clj", "(with-open [replacement", "(.close initial)"),
    ("VisualBasicBindings.vb", "If Console.ReadLine() IsNot Nothing Then", ""),
    ("FsharpBindings.fs", "if not (isNull (Console.ReadLine())) then", ""),
]:
    if close:
        edit("bindings/" + f, marker, close + "\n            " + marker)
    else:
        edit(
            "bindings/" + f,
            marker,
            marker
            + "\n"
            + ("                " if f.endswith("vb") else "        ")
            + "first.Close()",
        )
edit(
    "dotnet/Program.cs",
    "await using var second",
    "await first.CloseAsync();\nawait using var second",
)
edit(
    "go/provider.go", "for range 2 {", "for i := range 2 {\n        var release func()"
)
edit("go/provider.go", "defer c.Close()", "release = func() { check(c.Close()) }")
edit("go/provider.go", "defer c.Release()", "release = c.Release")
edit(
    "go/provider.go",
    "signal.Scan()",
    "signal.Scan(); if i == 0 {release()} else {defer release()}",
)
edit(
    "rust/src/main.rs",
    "if report_tokio(&first).await? {",
    "if report_tokio(&first).await? { drop(first);",
)
edit(
    "rust/src/main.rs",
    "let mut second = pool.get()?;",
    "drop(first); let mut second = pool.get()?;",
)
edit(
    "rust/src/main.rs",
    "pool.set_connect_options",
    "drop(first); pool.set_connect_options",
)
edit(
    "web/node-shared.js",
    "if ((await input.next()).done) break",
    "if ((await input.next()).done) break; await held.pop().release()",
)
edit(
    "web/probe.rb",
    "      second = pool.checkout",
    "      pool.checkin(first)\n      first = nil\n      second = pool.checkout",
)
edit(
    "web/probe.rb",
    "  pool.with do |first|\n    if first_checkout(first.backend_pid)",
    "  if pool.with { |first| first_checkout(first.backend_pid) }",
)
edit("web/probe.rb", "      end.value\n    end", "      end.value")
edit(
    "libpq/apr.c",
    "if (apr_reslist_acquire(pool, &second))",
    "apr_reslist_release(pool, first); first = NULL; if (apr_reslist_acquire(pool, &second))",
)
edit(
    "libpq/apr.c",
    "    apr_reslist_release(pool, first);\n",
    "    if (first) apr_reslist_release(pool, first);\n",
)
edit("libpq/tao.cpp", "auto second =", "first.reset(); auto second =")
edit(
    "libpq/PoolProbe.hs",
    r"""    withResource pool $ \first -> do
      next <- report first""",
    """    do
      next <- withResource pool report""",
)
edit(
    "libpq/lwt_probe.ml",
    """  Lwt_main.run (Lwt_pool.use pool (fun first ->
    if report first then Lwt_pool.use pool (fun second -> ignore (report second); Lwt.return_unit)
    else Lwt.return_unit));""",
    """  if Lwt_main.run (Lwt_pool.use pool (fun c -> Lwt.return (report c))) then
    Lwt_main.run (Lwt_pool.use pool (fun c -> ignore (report c); Lwt.return_unit));""",
)
edit(
    "libpq/rpool.R",
    "  held[[i]] <-",
    "  if (i == 2) poolReturn(held[[1]])\n  held[[i]] <-",
)
edit("libpq/rpool.R", "rev(held)", "tail(held,1)")
edit(
    "libpq/amp.php",
    "    $transaction =",
    "    if ($i) array_pop($held)->rollback();\n    $transaction =",
)
for f in ["mojo.pl", "mojo_update.pl"]:
    edit("libpq/" + f, "push @held, $db;", "")
edit(
    "libpq/norm_probe.nim",
    "  let db = dbs.pop()",
    "  if i == 2: dbs.add(held.pop())\n  let db = dbs.pop()",
)
edit(
    "other/lisp.lisp",
    "    (let* ((cert",
    "    (when held (postmodern:disconnect (pop held)))\n    (let* ((cert",
)
edit("other/client.cr", "  gets\n", "  gets\n  pool.release(held.pop)\n")
edit(
    "other/moon.lua",
    "if i == 2 then refresh() end",
    "if i == 2 then pool:release(held[1]); refresh() end",
)
edit(
    "other/moon.lua",
    "for _, c in ipairs(held) do pool:release(c) end",
    "pool:release(held[2])",
)
edit(
    "../pools/julia/probe.jl",
    "    readline()",
    "    readline()\n    Postgres.release(pool, pop!(held))",
)
edit(
    "../extra/rotation.erl",
    'io:get_line(""),',
    'io:get_line(""), poolboy:checkin(Pool, Client),',
)
edit("../extra/rotation.erl", "[poolboy:checkin(Pool,Conn) || Conn <- Held], ", "")
edit(
    "../extra/rotation.exs",
    'IO.gets("")',
    'IO.gets("")\n  :poolboy.checkin(pool, client)',
)
edit("../extra/rotation.exs", "  Enum.each(held, &:poolboy.checkin(pool, &1))", "")
edit(
    "../extra/rotation.dart",
    """      await pool.withConnection((first) async {
        await report(first);
        await pool.withConnection(report, settings: options());
      }, settings: options());""",
    """      await pool.withConnection(report, settings: options());
      await pool.withConnection(report, settings: options());""",
)
edit(
    "fixed/zeos.pas",
    "        Second := StockCheckout(Url);",
    "        First.Close; First := nil;\n        Second := StockCheckout(Url);",
)
edit(
    "fixed/zeos.pas",
    "      Held[2] :=",
    "      Held[1].Close; Held[1] := nil;\n      Held[2] :=",
)
edit("fixed/postgresql_native.d", "auto first =", "{ auto first =")
edit(
    "fixed/postgresql_native.d",
    "if (readln().length == 0) return;",
    "if (readln().length == 0) return; }",
)
edit("fixed/naviserver.tcl", "        ns_db releasehandle $first", "")
edit(
    "fixed/naviserver.tcl",
    "            set worker",
    "            ns_db releasehandle $first\n            set worker",
)
subprocess.run(
    [
        "bash",
        "-ec",
        """
cp tests/extensions/web/node-shared.js tests/extensions/web/dist/
bash tests/extensions/fixed/build.sh
bash tests/extra/build.sh erl
(cd tests/extra/bin && cp ../rotation.dart . && dart-sdk/bin/dart compile exe rotation.dart -o dart-pool)
cargo build --offline --locked --manifest-path tests/extensions/rust/Cargo.toml -j 2
""",
    ],
    check=True,
)
