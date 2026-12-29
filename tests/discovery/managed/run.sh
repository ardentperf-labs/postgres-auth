#!/bin/bash
set -eu
export PYTHONPATH="$PWD/tests"
export AUDIT="$(cd "$(dirname "$0")" && pwd)"
export OUT="$(mktemp -d)"
trap 'rm -rf "$OUT"' EXIT
javac -cp "tests/java/lib/*" -d "$OUT" "$AUDIT/Managed.java"
cp tests/dotnet/{Rotation.csproj,packages.lock.json} "$AUDIT/Program.cs" "$OUT"
dotnet build "$OUT/Rotation.csproj" --nologo -p:RestoreLockedMode=true -p:NuGetAudit=false >&2
if [[ ${1:-} == catalog ]]; then
  dotnet "$OUT/bin/Debug/net10.0/Rotation.dll" catalog
  javap -classpath "tests/java/lib/*" java.sql.DriverManager org.postgresql.{Driver,PGEnvironment,PGProperty,ds.common.BaseDataSource,ds.PGSimpleDataSource,ds.PGConnectionPoolDataSource,ds.PGPoolingDataSource,xa.PGXADataSource} | grep -Ei "^(public|  public.*(PGProperty |PGEnvironment |(Pooled|XA)?Connection\(|[sS]sl|[uU]ser|[pP]assword|[sS]ervice|[pP]roperty\(|URL\(|Url\(|[cC]onnect\(|[aA]uthentication))"
  exit
fi
python -u "$AUDIT/probe.py" "$@"
