#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p lib
for coord in \
  org/postgresql/postgresql/42.7.15 \
  com/zaxxer/HikariCP/7.0.2 \
  org/apache/commons/commons-dbcp2/2.14.0 \
  org/apache/commons/commons-pool2/2.13.1 \
  commons-logging/commons-logging/1.3.5 \
  org/slf4j/slf4j-api/2.0.17 \
  org/slf4j/slf4j-nop/2.0.17 \
  com/mchange/c3p0/0.15.1 \
  com/mchange/mchange-commons-java/0.7.1 \
  org/apache/tomcat/tomcat-jdbc/11.0.30 \
  org/apache/tomcat/tomcat-juli/11.0.30; do
  file="$(basename "${coord%/*}")-${coord##*/}.jar"
  curl --retry 3 -fsSL "https://repo.maven.apache.org/maven2/$coord/$file" -o "lib/$file"
done
sha256sum -c sha256sums
