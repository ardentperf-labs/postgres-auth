#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p lib
for pkg in spring-context spring-core spring-aop spring-expression spring-beans spring-jcl; do
  file="$pkg-6.2.18.jar"
  curl --retry 3 -fsSL "https://repo.maven.apache.org/maven2/org/springframework/$pkg/6.2.18/$file" -o "lib/$file"
done
curl --retry 3 -fsSL https://repo.maven.apache.org/maven2/org/springframework/cloud/spring-cloud-context/4.3.0/spring-cloud-context-4.3.0.jar -o lib/spring-cloud-context-4.3.0.jar
sha256sum -c sha256sums
javac -cp 'lib/*:../java/lib/*' Refresh.java Replace.java
(cd ../go && CGO_ENABLED=0 go build -p 2 -o bin/replace ../reload/replace.go)
for ext in cs fs vb; do
  mkdir -p bin/$ext
  cat > bin/$ext/App.${ext}proj <<EOF
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework></PropertyGroup>
  <ItemGroup>
    <Compile Include="../../Reload.$ext" />
    <PackageReference Include="Npgsql" Version="10.0.4" />
  </ItemGroup>
</Project>
EOF
  dotnet build "bin/$ext/App.${ext}proj" -o bin/$ext/dist
done
