#!/bin/bash
# All changes here are confined to the test image. Preserve the original sources
# used by the build fingerprint.
set -euo pipefail
dir=tests/discovery/managed
cp -r "$dir/wrappers/fs" /tmp/uri
sed -i 's/{cs.Username}@/{cs.Username}:{cs.Password}@/' /tmp/uri/Program.fs
cp -r tests/extensions/dotnet /tmp/providers
cp -r tests/extensions/dotnet /tmp/property
cp tests/input_lengths/Builder.cs /tmp/property/Program.cs
for group in fs vb; do cp -r "$dir/expanded/$group" "/tmp/$group"; done
sed -i '/^        | "periodic" ->/i\        | "callback" ->\n            let b = NpgsqlDataSourceBuilder(text)\n            b.UsePasswordProvider((fun _ -> password()), (fun _ _ -> ValueTask<string>(password()))).Build()' /tmp/fs/Program.fs
sed -i '/^            Case "periodic"/i\            Case "callback"\n                Dim source As New NpgsqlDataSourceBuilder(text)\n                source.UsePasswordProvider(Function(opts) Password(), Function(opts, token) New ValueTask(Of String)(Password()))\n                ds = source.Build()' /tmp/vb/Program.vb
for path in /tmp/{uri,providers,property,fs,vb}; do
    dotnet restore "$path" --locked-mode -p:NuGetAudit=false --source "$HOME/.nuget/packages"
    dotnet build "$path" --no-restore -o "$path/out"
done
# Increase only the wait for a physical login on a busy test host.
build="$OUT/wrappers"
sed 's/connectionTimeout=3000/connectionTimeout=180000/' "$dir/wrappers/ScalaPools.scala" >/tmp/ScalaPools.scala
scala=$(cat "$build/sc/cp")
java -cp "$scala" scala.tools.nsc.Main -classpath "$OUT/classes:$PWD/tests/java/lib/*:$scala" -d "$build/sc" /tmp/ScalaPools.scala
sed 's/connection-timeout 3000/connection-timeout 180000/' "$dir/wrappers/Next.clj" >/tmp/Next.clj
# Exercise the configuration setters used for the initial physical login.
cp="$OUT/classes:$PWD/tests/java/lib/HikariCP-7.0.2.jar"
kotlinc -cp "$cp" -d "$OUT/classes" tests/extensions/bindings/Bindings.kt
scalac -cp "$cp" -d "$OUT/classes" tests/extensions/bindings/ScalaBindings.scala
groovyc -cp "$cp" -d "$OUT/classes" tests/extensions/bindings/GroovyBindings.groovy
javac -cp 'tests/java/lib/*' -d "$OUT/classes" tests/native/jdbc/NativeJdbcCheck.java
