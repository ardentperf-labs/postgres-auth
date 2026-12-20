#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p bin
for ext in fs vb; do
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
kotlinc -cp "$pool" -d bin Rotation.kt
scalac -cp "$pool" -d bin Rotation.scala
groovyc -cp "$pool" -d bin Rotation.groovy
CRYSTAL_PATH="$PWD/bin:$(crystal env CRYSTAL_PATH)" crystal build --threads 2 rotation.cr -o bin/crystal
