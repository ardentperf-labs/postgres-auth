library(RPostgreSQL)
library(pool)
db <- dbPool(dbDriver("PostgreSQL"), dbname="postgres", minSize=0, maxSize=2)
input <- file("stdin", "r")
held <- list()
for (i in 1:2) {
  held[[i]] <- poolCheckout(db)
  cat(dbGetQuery(held[[i]], "select pg_backend_pid() as pid")$pid, "\n")
  flush(stdout())
  invisible(readLines(input, n=1))
}
invisible(lapply(held, poolReturn))
poolClose(db)
