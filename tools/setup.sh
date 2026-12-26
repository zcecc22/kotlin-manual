#!/bin/bash
# Downloads the pinned toolchain into tools/.work (not committed). Uses JAVA_HOME if it's already a JDK 25.
set -euo pipefail
W=${MANUAL_WORK:-$(cd "$(dirname "$0")" && pwd)/.work}; mkdir -p "$W/lib" "$W/out"; cd "$W"
get() { # sha256 url file
  [ -f "$3" ] && echo "$1  $3" | sha256sum -c --quiet 2>/dev/null && return
  curl -fsSL --retry 3 -o "$3.part" "$2"; echo "$1  $3.part" | sha256sum -c --quiet; mv "$3.part" "$3"
}
if [ ! -x jdk/bin/java ]; then
  if [ -n "${JAVA_HOME:-}" ] && grep -q '^JAVA_VERSION="25' "$JAVA_HOME/release" 2>/dev/null; then ln -sfn "$JAVA_HOME" jdk
  else
    get 760f91b22c3efc9bd1b64ff950598231be82928cc807e30691a0e7a2995a62c0 'https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5.1%2B2/OpenJDK25U-jdk_x64_linux_hotspot_25.0.5.1_2.tar.gz' jdk.tgz
    mkdir -p jdk && tar xzf jdk.tgz -C jdk --strip-components=1 && rm jdk.tgz
  fi
fi
if [ ! -x kotlinc/bin/kotlinc ]; then
  get eed3e0c994d7588d27f74e80c5623a97118006d78ed2c5bb756af97903815a27 https://github.com/JetBrains/kotlin/releases/download/v2.5.0/kotlin-compiler-2.5.0.zip kotlinc.zip
  python3 -I -m zipfile -e kotlinc.zip . && chmod +x kotlinc/bin/* && rm kotlinc.zip
fi
while read -r sum path; do get "$sum" "https://repo.maven.apache.org/maven2/$path" "lib/${path##*/}"; done <<'JARS'
d1d75aa01dffbb4d1c520e67e4c4e7f5f6174718e7cb4632412503f2f0e604fa org/jetbrains/kotlinx/kotlinx-coroutines-core-jvm/1.11.0/kotlinx-coroutines-core-jvm-1.11.0.jar
d4f7ee71da708af4719dceb6d3200c8f9dc5146ea1a812cb628ed53c64196f96 org/jetbrains/kotlinx/kotlinx-coroutines-test-jvm/1.11.0/kotlinx-coroutines-test-jvm-1.11.0.jar
db2eb98f585a408970ce726af9dfbaccbdfe5df498ccd9dba9918d208974302d org/jetbrains/kotlinx/kotlinx-serialization-core-jvm/1.13.0/kotlinx-serialization-core-jvm-1.13.0.jar
389b0dd9b4b952db889c160a2478b1cbe54680804f5315756108389dbe9df251 org/jetbrains/kotlinx/kotlinx-serialization-json-jvm/1.13.0/kotlinx-serialization-json-jvm-1.13.0.jar
555d6cf20fa1710884dd01b86cc5785397ba73e21ada2d4b784f5f1a14dcafc4 org/junit/jupiter/junit-jupiter-api/6.1.3/junit-jupiter-api-6.1.3.jar
a4774ae923c109544034aeae7c762cf017fbcdd1342403ba90e0921984b608c3 org/junit/platform/junit-platform-commons/6.1.3/junit-platform-commons-6.1.3.jar
48e2df636cab6563ced64dcdff8abb2355627cb236ef0bf37598682ddf742f1b org/opentest4j/opentest4j/1.3.0/opentest4j-1.3.0.jar
b509448ac506d607319f182537f0b35d71007582ec741832a1f111e5b5b70b38 org/apiguardian/apiguardian-api/1.1.2/apiguardian-api-1.1.2.jar
JARS
