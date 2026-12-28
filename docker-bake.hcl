# Only the offline check stage must run every time. Reuse toolchains across runs.
variable "TEST_JOBS" { default = null }
variable "CASES" { default = "" }

group "default" {
  targets = ["test"]
}

target "toolchain-check" {
  description = "Check catalog package availability and pinned SDKs"
  target = "toolchain-check"
  no-cache-filter = ["toolchain-check"]
  output = ["type=cacheonly"]
}

suites = {
  smoke      = "Check psycopg logins and psql certificate trust with a temporary Postgres"
  test       = "Refresh base reports and pages, or replay a catalog case"
  lengths    = "Measure first-login password limits"
  combined   = "Check password and certificate combinations"
  replace    = "Check replacement pools with Vault and OpenBao"
  native     = "Test Go, pgJDBC, psycopg and Python pools"
  live       = "Test live login and TLS reloads"
  extensions = "Test additional pools and credential providers"
  spring     = "Test Spring Boot Actuator refresh"
  site       = "Validate recorded results and rebuild the site"
  ui         = "Check the current site in Chromium and WebKit"
}

target "_checks" {
  matrix = { suite = keys(suites) }
  name = suite
  description = suites[suite]
  target = "results"
  args = {
    RUNNER = contains(["test", "lengths", "combined", "replace"], suite) ? "runner" : "${suite}-tests"
    SUITE = suite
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
