#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p bin
client=${1:-all}
for ext in fs vb; do
  [[ $client == all || $client == "$ext" ]] || continue
  mkdir -p bin/$ext
  cat > bin/$ext/App.${ext}proj <<EOF
<Project Sdk="Microsoft.NET.Sdk">
<PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework></PropertyGroup>
<ItemGroup>
<Compile Include="../../Rotation.$ext" />
<PackageReference Include="Npgsql" Version="10.0.4" />
</ItemGroup>
</Project>
EOF
  dotnet build bin/$ext/App.${ext}proj -o bin/$ext/dist
done
export JAVA_HOME=/usr/lib/jvm/default-java
pool=$(echo ../java/lib/HikariCP*.jar)
if [[ $client == all || $client == kotlin ]]; then kotlinc -cp "$pool" -d bin Rotation.kt; fi
if [[ $client == all || $client == scala ]]; then scalac -cp "$pool" -d bin Rotation.scala; fi
if [[ $client == all || $client == groovy ]]; then groovyc -cp "$pool" -d bin Rotation.groovy; fi
if [[ $client == all || $client == crystal ]]; then CRYSTAL_PATH="$PWD/bin:$(crystal env CRYSTAL_PATH)" crystal build --threads 2 rotation.cr -o bin/crystal; fi
