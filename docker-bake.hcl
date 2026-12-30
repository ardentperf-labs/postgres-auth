# Only the offline check stage must run every time. Reuse toolchains across runs.
variable "TEST_JOBS" { default = null }
variable "CASES" { default = "" }

group "default" {
  targets = ["test"]
}

group "lengths" {
  targets = CASES == "" ? ["catalog-lengths", "pq-lengths", "input-lengths"] : ["catalog-lengths"]
}

group "test" {
  targets = CASES == "" ? ["base", "pq-lengths", "input-lengths", "references", "discovery", "managed", "wrappers", "jvm", "implicit-net", "implicit-jvm", "implicit-native"] : ["base"]
}

target "jvm" {
  description = "Verify independent JVM driver TLS rotation and password lengths"
  target = "jvm-check"
  no-cache-filter = ["jvm-check"]
  output = ["type=cacheonly"]
}

target "wrappers" {
  description = "Verify framework credential rotation and precedence controls"
  target = "wrapper-check"
  args = { TEST_JOBS = TEST_JOBS }
  no-cache-filter = ["wrapper-check"]
  output = ["type=cacheonly"]
}

target "managed" {
  description = "Replay additional JVM pool, .NET, EF Core and independent driver cases"
  target = "managed-check"
  args = { CASES = CASES, TEST_JOBS = TEST_JOBS }
  no-cache-filter = ["managed-check"]
  output = ["type=cacheonly"]
}

target "discovery" {
  description = "Replay driver entry points, environment settings and default file locations"
  target = "lookup-results"
  args = { CASES = CASES, TEST_JOBS = TEST_JOBS }
  no-cache-filter = ["lookup-libpq", "lookup-async", "lookup-other", "lookup-managed", "lookup-report"]
  output = ["type=local,dest=."]
}

target "toolchain-check" {
  description = "Check catalog package availability and pinned SDKs"
  target = "toolchain-check"
  no-cache-filter = ["toolchain-check"]
  output = ["type=cacheonly"]
}

suites = {
  smoke      = "Check psycopg logins and psql certificate trust with a temporary Postgres"
  base       = "Refresh base reports and pages, or replay a catalog case"
  lengths    = "Measure first-login password limits"
  combined   = "Check password and certificate combinations"
  replace    = "Check replacement pools with Vault and OpenBao"
  native     = "Test Go, pgJDBC, psqlODBC, psycopg and Python pools"
  live       = "Test live login and TLS reloads"
  extensions = "Test additional pools and credential providers"
  spring     = "Test Spring Boot Actuator refresh"
  site       = "Validate recorded results and rebuild the site"
  ui         = "Check the current site in Chromium and WebKit"
}

target "_checks" {
  matrix = { suite = keys(suites) }
  name = suite == "lengths" ? "catalog-lengths" : suite
  description = suites[suite]
  target = "results"
  args = {
    RUNNER = contains(["base", "lengths", "combined", "replace"], suite) ? "runner" : "${suite}-tests"
    SUITE = suite == "base" ? "test" : suite
    CASES = CASES
    TEST_JOBS = TEST_JOBS
  }
  no-cache-filter = ["check"]
  output = ["type=local,dest=."]
}

target "coverage" {
  description = "Review four-field evidence and open searches without publishing results"
  target = "coverage"
  no-cache-filter = ["coverage-report"]
  output = ["type=local,dest=coverage"]
}

target "references" {
  description = "Test file references in connection strings without rebuilding the site"
  target = "reference-results"
  args = {
    CASES = CASES
    TEST_JOBS = TEST_JOBS
  }
  no-cache-filter = ["reference-base", "reference-services", "reference-login", "reference-formats", "reference-adapters", "reference-report"]
  output = ["type=local,dest=."]
}

target "matrix" {
  description = "Validate and export the local compatibility matrix with file references"
  target = "matrix-results"
  no-cache-filter = ["local-matrix"]
  output = ["type=local,dest=coverage"]
}

target "pq-lengths" {
  description = "Measure Go lib/pq password inputs at first login"
  target = "pq-length-results"
  args = { CASES = CASES, TEST_JOBS = TEST_JOBS }
  no-cache-filter = ["pq-length-check"]
  output = ["type=local,dest=."]
}

group "input-lengths" {
  targets = ["driver-lengths", "odbc-lengths", "managed-lengths", "hooks-lengths", "bindings-lengths", "nested-lengths"]
}

target "password-inputs" {
  matrix = { part = ["driver", "odbc", "managed", "hooks", "bindings", "nested"] }
  name = "${part}-lengths"
  target = "${part}-length-results"
  args = { CASES = CASES, TEST_JOBS = TEST_JOBS }
  no-cache-filter = ["${part}-length-check"]
  output = ["type=local,dest=."]
}

target "environment-net" {
  description = "Verify pooled Npgsql username rotation through PGUSER"
  target = "environment-net-results"
  no-cache-filter = ["environment-net-check"]
  output = ["type=local,dest=."]
}

target "implicit-jvm" {
  description = "Verify DBCP checkout arguments, reuse and settings across JVM bindings"
  target = "implicit-jvm-results"
  args = { CASES = CASES, TEST_JOBS = TEST_JOBS }
  no-cache-filter = ["implicit-jvm-check"]
  output = [CASES == "" ? "type=local,dest=." : "type=cacheonly"]
}

target "implicit-net" {
  description = "Check implicit Npgsql pools in C#, F#, Visual Basic and their wrappers"
  target = "implicit-net-results"
  no-cache-filter = ["implicit-net-check"]
  output = ["type=local,dest=."]
}

target "implicit-native" {
  description = "Test checkout of persistent connections and unixODBC driver manager pooling"
  target = "implicit-native-results"
  no-cache-filter = ["implicit-odbc", "implicit-persistent"]
  output = ["type=local,dest=."]
}
