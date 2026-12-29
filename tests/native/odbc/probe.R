library(DBI)
library(pool)
pooled <- commandArgs(trailingOnly = TRUE)[1] == "pooled"
if (pooled) {
  db <- dbPool(odbc::odbc(), dsn = "rotation", minSize = 1, maxSize = 2)
}
acquire <- function() {
  con <- if (pooled) poolCheckout(db) else dbConnect(odbc::odbc(), dsn = "rotation")
  cat(dbGetQuery(con, "select pg_backend_pid() as pid")[[1]], "\n")
  flush(stdout())
  con
}
release <- function(con) {
  if (pooled) poolReturn(con) else dbDisconnect(con)
}

input <- file("stdin", "r")
first <- acquire()
stopifnot(readLines(input, n = 1) == "r")
invisible(release(first))
first <- acquire()
if (identical(readLines(input, n = 1), "c")) {
  second <- tryCatch(acquire(), error = function(e) {
    if (!grepl("certificate verify failed", conditionMessage(e))) stop(e)
    cat("untrusted\n")
    flush(stdout())
    NULL
  })
  invisible(readLines(input, n = 1))
  if (!is.null(second)) invisible(release(second))
}
invisible(release(first))
if (pooled) poolClose(db)
