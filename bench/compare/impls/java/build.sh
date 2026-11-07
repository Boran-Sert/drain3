#!/bin/sh
# Build bric3/drain-java (core, no Gradle) and the runner. Needs a JDK 17+:
# set JAVA_HOME or have javac on PATH.
set -eu
cd "$(dirname "$0")"
COMMIT=dbbc2b981b8deafed9f6d4f166caa3a09b92e6c1
JAVAC=${JAVA_HOME:+$JAVA_HOME/bin/}javac
[ -d src/drain-java ] || git clone -q https://github.com/bric3/drain-java src/drain-java
git -C src/drain-java checkout -q "$COMMIT"
mkdir -p lib out
[ -s lib/jsr305.jar ] || curl -sfL -o lib/jsr305.jar https://repo1.maven.org/maven2/com/google/code/findbugs/jsr305/3.0.2/jsr305-3.0.2.jar
"$JAVAC" -nowarn -d out -cp lib/jsr305.jar $(find src/drain-java/drain-java-core/src/main/java -name '*.java') Run.java
