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

FROM jdbc AS native-tests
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
COPY --chown=ubuntu:ubuntu docs/assets/*.svg docs/assets/
COPY --from=native-go --chown=ubuntu:ubuntu /tmp/agents/ tests/go/bin/
COPY --chown=ubuntu:ubuntu tests/native/ tests/native/
COPY --chown=ubuntu:ubuntu tests/extensions/ tests/extensions/
COPY --chown=ubuntu:ubuntu tests/spring/ tests/spring/
COPY --chown=ubuntu:ubuntu tests/live/ tests/live/
COPY --chown=ubuntu:ubuntu tests/*.py tests/cases.json tests/*.sh tests/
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
ARG SUITE
ARG CASES
ARG TEST_JOBS
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g \
    ulimit -c 0 && exec tini -s -- python tests/check.py

FROM scratch AS results
COPY --from=check /home/ubuntu/postgres-auth/out/ /

FROM runner AS default
