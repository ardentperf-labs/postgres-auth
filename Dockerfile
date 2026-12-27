FROM ubuntu:26.04 AS toolchains
ENV DEBIAN_FRONTEND=noninteractive TZ=Etc/UTC LANG=C.UTF-8 \
    DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 JULIA_NUM_PRECOMPILE_TASKS=2
COPY tests/extra/ubuntu-packages.txt /tmp/packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential ca-certificates curl git python3-venv libpq-dev libssl-dev openssl \
    default-jdk-headless nodejs npm dotnet-sdk-10.0 cargo rustc liburing2 libnuma1 \
    libxslt1.1 libxml2-16 libicu78 zlib1g-dev libedit-dev xz-utils \
    $(cat /tmp/packages) && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL --retry 3 https://go.dev/dl/go1.27.5.linux-amd64.tar.gz -o /tmp/go.tar.gz && \
    echo '174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91  /tmp/go.tar.gz' | sha256sum -c - && \
    tar xzf /tmp/go.tar.gz -C /usr/local && rm /tmp/go.tar.gz
ENV PATH="/home/ubuntu/venv/bin:/usr/local/go/bin:${PATH}"
USER ubuntu
WORKDIR /home/ubuntu/postgres-auth
COPY --chown=ubuntu:ubuntu tests/requirements.txt tests/pgdg.sh tests/
RUN python3 -m venv ~/venv && pip install --no-cache-dir -r tests/requirements.txt && bash tests/pgdg.sh

FROM toolchains AS go-tests
COPY --chown=ubuntu:ubuntu tests/go/ tests/go/
RUN cd tests/go && export CGO_ENABLED=0 && go build -p 2 -o bin/current . && \
    go build -p 2 -modfile=previous.mod -o bin/previous . && bash earlier.sh
COPY --chown=ubuntu:ubuntu tests/providers/ tests/providers/
RUN bash tests/providers/setup.sh

FROM go-tests AS native-go
COPY --chown=ubuntu:ubuntu tests/native/workload/ tests/native/workload/
RUN cd tests/native/workload && export CGO_ENABLED=0 GOMAXPROCS=2 && \
    go build -mod=readonly -o /tmp/agents/workload . && \
    go build -mod=readonly -o /tmp/agents/spiffe-helper github.com/spiffe/spiffe-helper/cmd/spiffe-helper
COPY --chown=ubuntu:ubuntu tests/native/go/probe.go tests/native/go/
RUN cd tests/go && CGO_ENABLED=0 go build -p 2 -mod=readonly -o /tmp/agents/native ../native/go/probe.go

FROM toolchains AS swift-tests
COPY --chown=ubuntu:ubuntu tests/pools/swift/ tests/pools/swift/
RUN swift build --package-path tests/pools/swift --disable-automatic-resolution -j 2

FROM toolchains AS runner
COPY --chown=ubuntu:ubuntu tests/rust/ tests/rust/
RUN cd tests/rust && cargo build --locked --features libpq -j 2 && \
    cp target/debug/rotation target/debug/diesel-test && cargo build --locked -j 2
COPY --chown=ubuntu:ubuntu tests/extra/ tests/extra/
RUN bash tests/extra/sdks.sh all
COPY --chown=ubuntu:ubuntu tests/pools/julia/ tests/pools/julia/
COPY --chown=ubuntu:ubuntu tests/pools/setup.sh tests/pools/
RUN bash tests/pools/setup.sh pgjl
COPY --chown=ubuntu:ubuntu tests/java/deps.sh tests/java/sha256sums tests/java/
RUN bash tests/java/deps.sh
COPY --chown=ubuntu:ubuntu tests/dotnet/ tests/dotnet/
RUN cd tests/dotnet && dotnet restore --locked-mode && dotnet build --no-restore
COPY --chown=ubuntu:ubuntu tests/node/ tests/node/
RUN cd tests/node && npm ci --no-audit && node_modules/.bin/tsc --strict --target ES2022 --module node16 --outDir bin rotation.ts
RUN bash tests/extra/deps.sh && bash tests/extra/build.sh && bash tests/extra/compiled.sh
RUN bash tests/extra/runtimes.sh
COPY --chown=ubuntu:ubuntu tests/pools/ tests/pools/
RUN for client in tao pgd moon lwt norm pgzig zeos rpool amp nav; do bash tests/pools/setup.sh "$client" || exit 1; done
COPY --from=go-tests --chown=ubuntu:ubuntu /home/ubuntu/postgres-auth/tests/go/ tests/go/
COPY --from=go-tests --chown=ubuntu:ubuntu /home/ubuntu/postgres-auth/tests/providers/ tests/providers/
COPY --from=swift-tests /home/ubuntu/postgres-auth/tests/pools/swift/.build/debug/Probe tests/pools/swift/.build/debug/Probe
COPY --chown=ubuntu:ubuntu tests/java/ tests/java/
RUN javac -cp 'tests/java/lib/*' tests/java/Rotation.java
COPY --chown=ubuntu:ubuntu tests/reload/ tests/reload/
RUN bash tests/reload/setup.sh

# Compile shared Postmodern dependencies once before concurrent client starts.
RUN --network=none XDG_CACHE_HOME="$PWD/tests/extra/bin/cache" sbcl --non-interactive \
    --eval '(require :asdf)' --eval '(asdf:load-system :cl+ssl)' --eval '(asdf:load-system :postmodern)' \
    >/tmp/load.log 2>&1 && rm /tmp/load.log || { tail -100 /tmp/load.log; exit 1; }
COPY --chown=ubuntu:ubuntu docs/assets/*.svg docs/assets/
COPY --from=native-go --chown=ubuntu:ubuntu /tmp/agents/ tests/go/bin/
COPY --chown=ubuntu:ubuntu tests/native/ tests/native/
COPY --chown=ubuntu:ubuntu tests/extensions/ tests/extensions/
COPY --chown=ubuntu:ubuntu tests/spring/ tests/spring/
COPY --chown=ubuntu:ubuntu tests/live/ tests/live/
COPY --chown=ubuntu:ubuntu tests/*.py tests/*.json tests/*.sh tests/
COPY --chown=ubuntu:ubuntu site/ site/
ENV PREBUILT=1 TEST_JOBS=4
ENTRYPOINT ["bash","tests/docker-entry.sh"]

# Reuse the native clients' pinned dependencies without replacing those clients.
FROM swift-tests AS live-swift
COPY --chown=ubuntu:ubuntu tests/live/main.swift tests/pools/swift/Sources/Probe/main.swift
RUN --network=none swift build --package-path tests/pools/swift --disable-automatic-resolution -j 2

FROM go-tests AS live-go
COPY --chown=ubuntu:ubuntu tests/live/*.go tests/live/
RUN --network=none cd tests/go && export CGO_ENABLED=0 && \
    go build -mod=readonly -p 2 -o /tmp/pgx ../live/pgx.go && \
    go build -mod=readonly -p 2 -o /tmp/pq ../live/pq.go

FROM runner AS live-tests
COPY --from=live-swift --chown=ubuntu:ubuntu /home/ubuntu/postgres-auth/tests/pools/swift/.build/debug/Probe tests/live/bin/nio
COPY --from=live-go --chown=ubuntu:ubuntu /tmp/pgx /tmp/pq tests/live/bin/
RUN --network=none bash tests/live/build.sh
ENTRYPOINT ["python","tests/live/check.py"]

FROM runner AS default
