library(RPostgreSQL)
driver <- dbDriver("PostgreSQL")
input <- file("stdin", "r")
held <- list()
for (i in 1:2) {
  held[[i]] <- dbConnect(driver, dbname="postgres")
  cat(dbGetQuery(held[[i]], "select pg_backend_pid() as pid")$pid, "\n")
  flush(stdout())
  invisible(readLines(input, n=1))
}
invisible(lapply(held, dbDisconnect))
