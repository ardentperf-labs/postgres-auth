ARG RUNNER=runner

# Common fixture for every database suite. No database service or host mounts.
FROM ubuntu:26.04 AS postgres
ENV DEBIAN_FRONTEND=noninteractive TZ=Etc/UTC LANG=C.UTF-8 \
    PATH="/home/ubuntu/venv/bin:${PATH}"
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl python3-venv libpq5 openssl unzip tini \
    liburing2 libnuma1 libxslt1.1 libxml2-16 libicu78 && rm -rf /var/lib/apt/lists/*
USER ubuntu
WORKDIR /home/ubuntu/postgres-auth
COPY --chown=ubuntu:ubuntu tests/requirements.txt tests/pgdg.sh tests/
RUN python3 -m venv ~/venv && pip install --no-cache-dir -r tests/requirements.txt && bash tests/pgdg.sh

FROM postgres AS smoke-tests
COPY --chown=ubuntu:ubuntu tests/ tests/

FROM postgres AS downloads
ARG TARGETARCH
COPY --chown=ubuntu:ubuntu tests/download.py tests/

FROM downloads AS providers
COPY --chown=ubuntu:ubuntu tests/providers/ tests/providers/
RUN mkdir -p tests/providers/bin && cd tests/providers/bin && \
    python ../../download.py ../downloads.toml && \
    unzip -q vault.zip vault && tar xzf bao.tar.gz bao && rm vault.zip bao.tar.gz

FROM downloads AS sdks
COPY --chown=ubuntu:ubuntu tests/extra/sdks.toml tests/extra/
RUN mkdir -p tests/extra/bin/crystal-sdk && cd tests/extra/bin && \
    python ../../download.py ../sdks.toml && \
    tar xzf crystal.tar.gz -C crystal-sdk --strip-components=1 && tar xzf julia.tar.gz && \
    unzip -q dart.zip && rm crystal.tar.gz julia.tar.gz dart.zip

# Check the large catalog's platform dependencies on smaller CI runners.
FROM sdks AS toolchain-check
USER root
COPY tests/extra/ubuntu-packages.txt /tmp/packages
RUN apt-get update && apt-get --simulate install --no-install-recommends $(cat /tmp/packages)
USER ubuntu
RUN --network=none cd tests/extra/bin && crystal-sdk/bin/crystal --version && \
    julia-*/bin/julia --version && dart-sdk/bin/dart --version

FROM downloads AS jdbc
USER root
RUN apt-get update && apt-get install -y --no-install-recommends default-jdk-headless && rm -rf /var/lib/apt/lists/*
USER ubuntu
COPY --chown=ubuntu:ubuntu tests/java/deps.sh tests/java/sha256sums tests/java/
RUN bash tests/java/deps.sh

FROM jdbc AS managed-clients
USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
    dotnet-sdk-10.0 kotlin scala groovy clojure && rm -rf /var/lib/apt/lists/*
USER ubuntu
ENV OUT=/home/ubuntu/managed-build DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1
COPY --chown=ubuntu:ubuntu tests/extensions/java/ tests/extensions/java/
RUN bash tests/extensions/java/deps.sh
COPY --chown=ubuntu:ubuntu tests/extensions/bindings/Bridge.java tests/extensions/bindings/
COPY --chown=ubuntu:ubuntu tests/java/Rotation.java tests/java/
COPY --chown=ubuntu:ubuntu tests/discovery/managed/expanded/ tests/discovery/managed/expanded/
RUN bash tests/discovery/managed/expanded/prepare.sh
COPY --chown=ubuntu:ubuntu tests/ tests/

FROM managed-clients AS jvm-check
RUN bash tests/discovery/managed/jvm/compile.sh
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    exec tini -s -- python tests/discovery/managed/jvm/check.py

FROM managed-clients AS managed-check
ARG TEST_JOBS
ARG CASES
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    exec tini -s -- python tests/discovery/managed/expanded/check.py $CASES

FROM managed-clients AS wrapper-clients
RUN bash tests/discovery/managed/wrappers/prepare.sh

FROM wrapper-clients AS environment-net-check
RUN --network=none exec tini -s -- python tests/process_env/dotnet/check.py
FROM scratch AS environment-net-results
COPY --from=environment-net-check /home/ubuntu/postgres-auth/tests/process_env/dotnet/results.json /tests/process_env/dotnet/

FROM wrapper-clients AS wrapper-check
ARG TEST_JOBS
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    exec tini -s -- python tests/discovery/managed/wrappers/check.py

FROM jdbc AS go-sdk
USER root
COPY --chown=ubuntu:ubuntu tests/go/sdk.toml tests/go/
RUN python tests/download.py tests/go/sdk.toml && tar xzf go.tar.gz -C /usr/local && rm go.tar.gz
ENV PATH="/usr/local/go/bin:${PATH}"
USER ubuntu

FROM go-sdk AS native-go
COPY --chown=ubuntu:ubuntu tests/go/go.mod tests/go/go.sum tests/go/
COPY --chown=ubuntu:ubuntu tests/native/workload/ tests/native/workload/
RUN cd tests/native/workload && export CGO_ENABLED=0 GOMAXPROCS=2 && \
    go build -mod=readonly -o /tmp/agents/workload . && \
    go build -mod=readonly -o /tmp/agents/spiffe-helper github.com/spiffe/spiffe-helper/cmd/spiffe-helper
COPY --chown=ubuntu:ubuntu tests/native/go/probe.go tests/native/go/
RUN cd tests/go && CGO_ENABLED=0 go build -p 2 -mod=readonly -o /tmp/agents/native ../native/go/probe.go

FROM jdbc AS native-odbc
USER root
COPY tests/native/odbc/packages.txt /tmp/odbc-packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential unixodbc-dev npm libnode-dev $(cat /tmp/odbc-packages) && rm -rf /var/lib/apt/lists/*
USER ubuntu
COPY --chown=ubuntu:ubuntu tests/pools/setup.sh tests/pools/sources tests/pools/
COPY --chown=ubuntu:ubuntu tests/native/odbc/package*.json tests/native/odbc/install.sh tests/native/odbc/
RUN bash tests/native/odbc/install.sh
COPY --chown=ubuntu:ubuntu tests/native/odbc/probe.c tests/native/odbc/
RUN gcc -Wall -Wextra -Werror tests/native/odbc/probe.c -lodbc -o /tmp/odbc-probe

FROM native-odbc AS native-tests
COPY --from=native-go --chown=ubuntu:ubuntu /tmp/agents/ tests/go/bin/
COPY --chown=ubuntu:ubuntu tests/ tests/
ENV PREBUILT=1

FROM go-sdk AS go-tests
COPY --chown=ubuntu:ubuntu tests/go/ tests/go/
RUN cd tests/go && export CGO_ENABLED=0 && go build -p 2 -o bin/current . && \
    go build -p 2 -modfile=previous.mod -o bin/previous . && bash earlier.sh

FROM go-sdk AS toolchains
ENV DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 JULIA_NUM_PRECOMPILE_TASKS=2
USER root
COPY tests/extra/ubuntu-packages.txt /tmp/packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    $(cat /tmp/packages) && rm -rf /var/lib/apt/lists/*
USER ubuntu

FROM toolchains AS swift-tests
COPY --chown=ubuntu:ubuntu tests/pools/swift/ tests/pools/swift/
RUN swift build --package-path tests/pools/swift --disable-automatic-resolution -j 2

FROM toolchains AS clients
COPY --chown=ubuntu:ubuntu tests/rust/ tests/rust/
RUN cd tests/rust && cargo build --locked --features libpq -j 2 && \
    cp target/debug/rotation target/debug/diesel-test && cargo build --locked -j 2
COPY --from=sdks --chown=ubuntu:ubuntu /home/ubuntu/postgres-auth/tests/extra/ tests/extra/
COPY --chown=ubuntu:ubuntu tests/extra/ tests/extra/
RUN cd tests/extra/bin && cp ../rotation.dart ../pubspec.yaml ../pubspec.lock . && \
    dart-sdk/bin/dart pub get --enforce-lockfile && dart-sdk/bin/dart compile exe rotation.dart -o dart-pool
ENV PATH="/home/ubuntu/postgres-auth/tests/extra/bin/crystal-sdk/bin:${PATH}"
COPY --chown=ubuntu:ubuntu tests/pools/julia/ tests/pools/julia/
COPY --chown=ubuntu:ubuntu tests/pools/setup.sh tests/pools/
RUN bash tests/pools/setup.sh pgjl
COPY --chown=ubuntu:ubuntu tests/dotnet/ tests/dotnet/
RUN cd tests/dotnet && dotnet restore --locked-mode && dotnet build --no-restore
COPY --chown=ubuntu:ubuntu tests/node/ tests/node/
RUN cd tests/node && npm ci --no-audit && node_modules/.bin/tsc --strict --target ES2022 --module node16 --outDir bin rotation.ts
RUN bash tests/extra/deps.sh && bash tests/extra/build.sh && bash tests/extra/compiled.sh
RUN bash tests/extra/runtimes.sh
COPY --chown=ubuntu:ubuntu tests/pools/ tests/pools/
RUN for client in tao pgd moon lwt norm pgzig zeos rpool amp nav; do bash tests/pools/setup.sh "$client" || exit 1; done
COPY --from=go-tests --chown=ubuntu:ubuntu /home/ubuntu/postgres-auth/tests/go/ tests/go/
COPY --from=providers --chown=ubuntu:ubuntu /home/ubuntu/postgres-auth/tests/providers/ tests/providers/
COPY --from=swift-tests /home/ubuntu/postgres-auth/tests/pools/swift/.build/debug/Probe tests/pools/swift/.build/debug/Probe
COPY --chown=ubuntu:ubuntu tests/java/ tests/java/
RUN javac -cp 'tests/java/lib/*' tests/java/Rotation.java
COPY --chown=ubuntu:ubuntu tests/reload/ tests/reload/
RUN bash tests/reload/setup.sh

# Compile shared Postmodern dependencies once before concurrent client starts.
RUN --network=none XDG_CACHE_HOME="$PWD/tests/extra/bin/cache" sbcl --non-interactive \
    --eval '(require :asdf)' --eval '(asdf:load-system :cl+ssl)' --eval '(asdf:load-system :postmodern)' \
    >/tmp/load.log 2>&1 && rm /tmp/load.log || { tail -100 /tmp/load.log; exit 1; }

FROM clients AS runner
USER root
COPY tests/native/odbc/packages.txt /tmp/odbc-packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    $(cat /tmp/odbc-packages) && rm -rf /var/lib/apt/lists/*
USER ubuntu
COPY --from=native-odbc /home/ubuntu/postgres-auth/tests/native/odbc/node_modules/ tests/native/odbc/node_modules/
COPY --from=native-odbc /home/ubuntu/postgres-auth/tests/extra/bin/rlib/odbc/ tests/extra/bin/rlib/odbc/
COPY --from=native-odbc /tmp/odbc-probe /tmp/odbc-probe
COPY --chown=ubuntu:ubuntu tests/pq_lengths/ tests/pq_lengths/
COPY --chown=ubuntu:ubuntu tests/discovery/ tests/discovery/
COPY --chown=ubuntu:ubuntu tests/references/ tests/references/
COPY --chown=ubuntu:ubuntu docs/assets/*.svg docs/assets/
COPY --from=native-go --chown=ubuntu:ubuntu /tmp/agents/ tests/go/bin/
COPY --chown=ubuntu:ubuntu tests/native/ tests/native/
COPY --chown=ubuntu:ubuntu tests/extensions/ tests/extensions/
COPY --chown=ubuntu:ubuntu tests/spring/ tests/spring/
COPY --chown=ubuntu:ubuntu tests/live/ tests/live/
COPY --chown=ubuntu:ubuntu tests/*.py tests/cases.json tests/api_channels.json tests/*.sh tests/
COPY --chown=ubuntu:ubuntu docs/CNAME docs/
COPY --chown=ubuntu:ubuntu site/ site/
ENV PREBUILT=1
ENTRYPOINT ["python","tests/check.py"]

# Reuse the native clients' pinned dependencies without replacing those clients.
FROM swift-tests AS live-swift
COPY --chown=ubuntu:ubuntu tests/live/main.swift tests/pools/swift/Sources/Probe/main.swift
RUN --network=none swift build --package-path tests/pools/swift --disable-automatic-resolution -j 2

FROM go-tests AS live-go
COPY --chown=ubuntu:ubuntu tests/live/*.go tests/live/
RUN --network=none cd tests/go && export CGO_ENABLED=0 && \
    go build -mod=readonly -p 2 -o /tmp/pgx ../live/pgx.go && \
    go build -mod=readonly -p 2 -o /tmp/pq ../live/pq.go

FROM clients AS live-tests
COPY --from=live-swift --chown=ubuntu:ubuntu /home/ubuntu/postgres-auth/tests/pools/swift/.build/debug/Probe tests/live/bin/nio
COPY --from=live-go --chown=ubuntu:ubuntu /tmp/pgx /tmp/pq tests/live/bin/
COPY --chown=ubuntu:ubuntu tests/live/ tests/live/
RUN --network=none bash tests/live/build.sh
COPY --chown=ubuntu:ubuntu tests/*.py tests/
ENTRYPOINT ["python","tests/live/check.py"]

FROM swift-tests AS fixed-swift
COPY --chown=ubuntu:ubuntu tests/extensions/fixed/main.swift tests/pools/swift/Sources/Probe/main.swift
RUN --network=none swift build --package-path tests/pools/swift --disable-automatic-resolution -j 2

# Keep generated reports out of the dependency layers.
FROM clients AS extensions-tests
USER root
RUN apt-get update && apt-get install -y --no-install-recommends ruby-dev && rm -rf /var/lib/apt/lists/*
USER ubuntu
COPY --chown=ubuntu:ubuntu tests/extensions/web/Gemfile* tests/extensions/web/package*.json tests/extensions/web/
RUN cd tests/extensions/web && BUNDLE_PATH="$PWD/vendor/bundle" BUNDLE_FROZEN=true bundle3.3 install --jobs 2 && \
    npm ci --no-audit
COPY --chown=ubuntu:ubuntu tests/extensions/rust/Cargo.* tests/extensions/rust/
COPY --chown=ubuntu:ubuntu tests/extensions/rust/src/ tests/extensions/rust/src/
RUN cargo build --locked --manifest-path tests/extensions/rust/Cargo.toml -j 2
COPY --chown=ubuntu:ubuntu tests/extensions/go/provider.go tests/extensions/go/
RUN cd tests/go && go build -mod=readonly -p 2 -o ../extensions/go/bin/provider ../extensions/go/provider.go
COPY --chown=ubuntu:ubuntu tests/extensions/ tests/extensions/
COPY --from=fixed-swift --chown=ubuntu:ubuntu /home/ubuntu/postgres-auth/tests/pools/swift/.build/debug/Probe tests/extensions/fixed/bin/nio
RUN bash tests/extensions/java/deps.sh && bash tests/extensions/fixed/build.sh
RUN --network=none cd tests/extensions/web && node_modules/.bin/tsc --strict --allowJs --esModuleInterop --module node16 --outDir dist probe.ts
COPY --chown=ubuntu:ubuntu tests/*.py tests/cases.json tests/

FROM providers AS spring-tests
USER root
RUN apt-get update && apt-get install -y --no-install-recommends maven openjdk-21-jdk-headless && rm -rf /var/lib/apt/lists/*
USER ubuntu
ENV JAVA_HOME=/usr/lib/jvm/java-21-openjdk-${TARGETARCH}
ENV PATH="${JAVA_HOME}/bin:${PATH}"
COPY --chown=ubuntu:ubuntu tests/spring/pom.xml tests/spring/
COPY --chown=ubuntu:ubuntu tests/spring/src/ tests/spring/src/
RUN cd tests/spring && mvn -B -q clean package
COPY --chown=ubuntu:ubuntu tests/spring/check.py tests/spring/application.properties tests/spring/
COPY --chown=ubuntu:ubuntu tests/*.py tests/

# Rendering recorded results and checking the UI don't require driver SDKs.
FROM ubuntu:26.04 AS site-tools
ENV DEBIAN_FRONTEND=noninteractive PATH="/home/ubuntu/venv/bin:${PATH}"
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates python3-venv nodejs tini && \
    rm -rf /var/lib/apt/lists/*
USER ubuntu
WORKDIR /home/ubuntu/postgres-auth
RUN python3 -m venv ~/venv

FROM site-tools AS site-tests
COPY --chown=ubuntu:ubuntu tests/requirements.txt tests/
RUN pip install --no-cache-dir -r tests/requirements.txt
COPY --chown=ubuntu:ubuntu tests/ tests/
COPY --chown=ubuntu:ubuntu docs/assets/*.svg docs/assets/
COPY --chown=ubuntu:ubuntu docs/CNAME docs/
COPY --chown=ubuntu:ubuntu site/ site/

FROM site-tools AS ui-tests
USER root
RUN apt-get update && apt-get install -y --no-install-recommends npm libatomic1 && \
    pip install --no-cache-dir playwright==1.66.1 && playwright install-deps chromium webkit && \
    rm -rf /var/lib/apt/lists/*
USER ubuntu
RUN playwright install --only-shell chromium webkit
COPY --chown=ubuntu:ubuntu tests/ui/package*.json tests/ui/
RUN npm ci --prefix tests/ui --no-audit
COPY --chown=ubuntu:ubuntu tests/ tests/
COPY --chown=ubuntu:ubuntu docs/ docs/
# The UI consumes the same validated selection and compares it to the raw reports.
COPY --from=site-tests /home/ubuntu/venv/ /home/ubuntu/venv/

# Export the complete review. BuildKit may truncate long step logs.
FROM site-tests AS coverage-report
RUN --network=none python tests/build.py --coverage > /tmp/credentials.txt && \
    tail -1 /tmp/credentials.txt

FROM scratch AS coverage
COPY --from=coverage-report /tmp/credentials.txt /credentials.txt

# Bake reruns this stage offline, then exports only successfully staged files.
FROM ${RUNNER} AS check
COPY --chown=ubuntu:ubuntu tests/process_env/ tests/process_env/
COPY --chown=ubuntu:ubuntu tests/implicit_net/ tests/implicit_net/
COPY --chown=ubuntu:ubuntu tests/implicit_native/ tests/implicit_native/
COPY --chown=ubuntu:ubuntu tests/implicit_jvm/ tests/implicit_jvm/
COPY --chown=ubuntu:ubuntu tests/input_lengths/ tests/input_lengths/
ARG SUITE
ARG CASES
ARG TEST_JOBS
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    ulimit -c 0 && exec tini -s -- python tests/check.py

# Include the matrix data only when this suite exported the corresponding page.
RUN if [ -f out/docs/matrix/index.html ]; then cp docs/matrix/tests.json out/docs/matrix/; fi

FROM scratch AS results
COPY --from=check /home/ubuntu/postgres-auth/out/ /

# File references share the pinned clients, but each variant builds in isolation.
FROM go-tests AS reference-go
COPY --chown=ubuntu:ubuntu tests/references/independent/client.go tests/go/reference/main.go
RUN --network=none cd tests/go && CGO_ENABLED=0 go build -mod=readonly -p 2 -o /tmp/reference ./reference

FROM runner AS reference-clients
COPY --chown=ubuntu:ubuntu tests/references/ /probe/
COPY --from=reference-go /tmp/reference /probe/independent/go-test
ARG TEST_JOBS
ARG CASES

FROM reference-clients AS reference-base
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    mkdir observations && \
    if [ -z "$CASES" ] || [ "$CASES" = "base" ]; then exec tini -s -- bash /probe/run.sh base; fi

FROM reference-clients AS reference-services
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    mkdir observations && \
    if [ -z "$CASES" ] || [ "$CASES" = "services" ]; then exec tini -s -- bash /probe/run.sh services; fi

FROM reference-clients AS reference-login
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    mkdir observations && \
    if [ -z "$CASES" ] || [ "$CASES" = "login" ]; then exec tini -s -- bash /probe/run.sh login; fi

FROM reference-clients AS reference-formats
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    mkdir observations && \
    if [ -z "$CASES" ] || [ "$CASES" = "formats" ]; then exec tini -s -- bash /probe/run.sh formats; fi

FROM reference-clients AS reference-adapters
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    mkdir observations && \
    if [ -z "$CASES" ] || [ "$CASES" = "adapters" ]; then exec tini -s -- bash /probe/run.sh adapters; fi

FROM scratch AS reference-data
COPY --from=reference-base /home/ubuntu/postgres-auth/observations/ /
COPY --from=reference-services /home/ubuntu/postgres-auth/observations/ /
COPY --from=reference-login /home/ubuntu/postgres-auth/observations/ /
COPY --from=reference-formats /home/ubuntu/postgres-auth/observations/ /
COPY --from=reference-adapters /home/ubuntu/postgres-auth/observations/ /

FROM site-tests AS reference-report
COPY --from=reference-data / /observations/
ARG CASES
RUN --network=none python tests/reference_matrix.py

FROM scratch AS reference-results
COPY --from=reference-report /home/ubuntu/postgres-auth/out/ /

FROM site-tests AS local-matrix
RUN --network=none python tests/build.py --matrix > /tmp/matrix.json && \
    python tests/test_reference_matrix.py /tmp/matrix.json

FROM scratch AS matrix-results
COPY --from=local-matrix /tmp/matrix.json /matrix.json

FROM go-tests AS lookup-go
COPY --chown=ubuntu:ubuntu tests/discovery/async/client.go tests/go/discovery/main.go
RUN --network=none cd tests/go && CGO_ENABLED=0 go build -mod=readonly -p 2 -o /tmp/client ./discovery

FROM runner AS lookup-clients
ARG TEST_JOBS
ARG CASES
COPY --chown=ubuntu:ubuntu tests/discovery/ tests/discovery/
COPY --from=lookup-go /tmp/client tests/discovery/async/client
COPY --chown=ubuntu:ubuntu tests/discovery/other/ /other/
COPY --chown=ubuntu:ubuntu tests/discovery/libpq/ /audit/
COPY --chown=ubuntu:ubuntu tests/references/probe.py /audit/
USER root
RUN mkdir -p /etc/postgresql-common && ln -s /proc/self/cwd/use-system-service /etc/postgresql-common/pg_service.conf
USER ubuntu
FROM lookup-clients AS lookup-libpq
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    exec tini -s -- bash tests/discovery/replay.sh libpq

FROM lookup-clients AS lookup-async
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    exec tini -s -- bash tests/discovery/replay.sh async

FROM lookup-clients AS lookup-other
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    exec tini -s -- bash tests/discovery/replay.sh other

FROM lookup-clients AS lookup-managed
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    exec tini -s -- bash tests/discovery/replay.sh managed

FROM site-tests AS lookup-report
COPY --from=lookup-libpq /home/ubuntu/postgres-auth/observations/ /observations/
COPY --from=lookup-async /home/ubuntu/postgres-auth/observations/ /observations/
COPY --from=lookup-other /home/ubuntu/postgres-auth/observations/ /observations/
COPY --from=lookup-managed /home/ubuntu/postgres-auth/observations/ /observations/
ARG CASES
RUN --network=none python tests/discovery_matrix.py

FROM scratch AS lookup-results
COPY --from=lookup-report /home/ubuntu/postgres-auth/out/ /

FROM go-tests AS pq-length-clients
COPY --chown=ubuntu:ubuntu tests/pq_lengths/client.go tests/pq_lengths/
COPY --chown=ubuntu:ubuntu tests/extensions/go/provider.go tests/extensions/go/
RUN --network=none cd tests/go && export CGO_ENABLED=0 && \
    go build -mod=readonly -p 2 -o /tmp/pq-login ../pq_lengths/client.go && \
    go build -mod=readonly -p 2 -o /tmp/pq-factory ../extensions/go/provider.go

FROM smoke-tests AS pq-length-check
COPY --from=pq-length-clients /tmp/pq-login /tmp/pq-factory tests/pq_lengths/bin/
ARG CASES
ARG TEST_JOBS
RUN --network=none exec tini -s -- python tests/pq_lengths/check.py

FROM scratch AS pq-length-results
COPY --from=pq-length-check /home/ubuntu/postgres-auth/out/ /

FROM go-tests AS length-go
COPY --chown=ubuntu:ubuntu tests/input_lengths/pgx.go tests/input_lengths/
RUN --network=none cd tests/go && CGO_ENABLED=0 go build -mod=readonly -o /tmp/pgx-length ../input_lengths/pgx.go

FROM runner AS length-compiled
RUN --network=none PYTHONPATH=tests python -c "import evidence;print(evidence.fingerprint())" > /tmp/length-original
COPY --chown=ubuntu:ubuntu tests/input_lengths/build.sh tests/input_lengths/
RUN --network=none bash tests/input_lengths/build.sh
COPY --from=length-go /tmp/pgx-length /tmp/pgx-length

FROM length-compiled AS driver-length-clients
ENV LENGTH_VARIANTS=1
COPY --chown=ubuntu:ubuntu tests/input_lengths/ tests/input_lengths/

FROM driver-length-clients AS driver-length-check
ARG CASES
ARG TEST_JOBS
RUN --network=none ulimit -c 0 && exec tini -s -- python tests/input_lengths/check.py driver

FROM scratch AS driver-length-results
COPY --from=driver-length-check /home/ubuntu/postgres-auth/out/ /

FROM native-odbc AS odbc-length-build
COPY --chown=ubuntu:ubuntu tests/input_lengths/odbc.c tests/input_lengths/
RUN --network=none cc tests/input_lengths/odbc.c -lodbc -o /tmp/odbc-length

FROM runner AS odbc-length-clients
COPY --from=odbc-length-build /tmp/odbc-length /tmp/odbc-length
COPY --chown=ubuntu:ubuntu tests/input_lengths/ tests/input_lengths/

FROM odbc-length-clients AS odbc-length-check
ARG CASES
ARG TEST_JOBS
RUN --network=none ulimit -c 0 && exec tini -s -- python tests/input_lengths/check.py odbc

FROM scratch AS odbc-length-results
COPY --from=odbc-length-check /home/ubuntu/postgres-auth/out/ /

FROM managed-clients AS managed-length-clients
COPY --chown=ubuntu:ubuntu tests/input_lengths/ tests/input_lengths/
RUN --network=none java -cp "$(cat "$OUT/compiler/cp")" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -jvm-target 17 -no-stdlib -no-reflect -cp "$(cat "$OUT/jasync/cp")" -d "$OUT/jasync" tests/input_lengths/Password.kt

FROM managed-length-clients AS managed-length-check
ARG CASES
ARG TEST_JOBS
RUN --network=none ulimit -c 0 && exec tini -s -- python tests/input_lengths/check.py managed

FROM scratch AS managed-length-results
COPY --from=managed-length-check /home/ubuntu/postgres-auth/out/ /

FROM extensions-tests AS hooks-length-clients
COPY --chown=ubuntu:ubuntu tests/input_lengths/hooks.sh tests/input_lengths/params.c tests/input_lengths/
RUN --network=none bash tests/input_lengths/hooks.sh
COPY --chown=ubuntu:ubuntu tests/input_lengths/ tests/input_lengths/

FROM hooks-length-clients AS hooks-length-check
ARG CASES
ARG TEST_JOBS
RUN --network=none ulimit -c 0 && exec tini -s -- python tests/input_lengths/check.py hooks

FROM scratch AS hooks-length-results
COPY --from=hooks-length-check /home/ubuntu/postgres-auth/out/ /

FROM wrapper-clients AS bindings-length-clients
COPY --chown=ubuntu:ubuntu tests/input_lengths/ tests/input_lengths/
RUN --network=none bash tests/input_lengths/bindings.sh

FROM bindings-length-clients AS bindings-length-check
ARG CASES
ARG TEST_JOBS
RUN --network=none ulimit -c 0 && exec tini -s -- python tests/input_lengths/check.py bindings

FROM scratch AS bindings-length-results
COPY --from=bindings-length-check /home/ubuntu/postgres-auth/out/ /

FROM driver-length-clients AS nested-length-check
ARG CASES
ARG TEST_JOBS
RUN --network=none ulimit -c 0 && exec tini -s -- python tests/input_lengths/nested.py

FROM scratch AS nested-length-results
COPY --from=nested-length-check /home/ubuntu/postgres-auth/out/ /

FROM wrapper-clients AS implicit-jvm-clients
RUN --network=none bash tests/implicit_jvm/compile.sh

FROM implicit-jvm-clients AS implicit-jvm-check
ARG CASES
ARG TEST_JOBS
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    exec tini -s -- python tests/implicit_jvm/check.py $CASES

FROM scratch AS implicit-jvm-results
COPY --from=implicit-jvm-check /home/ubuntu/postgres-auth/tests/implicit_jvm/results.json /tests/implicit_jvm/results.json

FROM wrapper-clients AS implicit-net-clients
RUN --network=none cd tests/discovery/managed && \
    cp ../../implicit_net/Program.cs expanded/cs/ && \
    cp ../../implicit_net/Program.vb expanded/vb/ && \
    cp ../../implicit_net/Program.fs wrappers/fs/ && \
    for project in expanded/cs expanded/vb wrappers/fs; do dotnet build "$project" --no-restore || exit 1; done

FROM implicit-net-clients AS implicit-net-check
RUN --network=none exec tini -s -- python tests/implicit_net/check.py

FROM scratch AS implicit-net-results
COPY --from=implicit-net-check /home/ubuntu/postgres-auth/tests/implicit_net/results.json /tests/implicit_net/results.json

# Check driver-managed checkout by connection arguments, with no external services.
FROM native-tests AS implicit-odbc
RUN --network=none gcc -Wall -Wextra -Werror tests/implicit_native/checkout.c -lodbc -o /tmp/checkout && \
    exec tini -s -- python tests/implicit_native/check.py odbc

FROM clients AS implicit-persistent
COPY --chown=ubuntu:ubuntu tests/*.py tests/cases.json tests/
COPY --chown=ubuntu:ubuntu tests/implicit_native/ tests/implicit_native/
RUN --network=none exec tini -s -- python tests/implicit_native/check.py persistent

FROM scratch AS implicit-native-results
COPY --from=implicit-odbc /home/ubuntu/postgres-auth/out/ /
COPY --from=implicit-persistent /home/ubuntu/postgres-auth/out/ /

FROM runner AS default
