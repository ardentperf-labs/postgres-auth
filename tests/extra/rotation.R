library(RPostgreSQL)
driver <- dbDriver("PostgreSQL")
idle <- list()
borrow <- function() {
  if (!length(idle)) return(dbConnect(driver, dbname="postgres"))
  con <- idle[[1]]
  idle <<- idle[-1]
  con
}
input <- file("stdin", "r")
held <- list()
for (i in 1:2) {
  held[[i]] <- if (Sys.getenv("DIRECT") == "yes") dbConnect(driver, dbname="postgres") else borrow()
  cat(dbGetQuery(held[[i]], "select pg_backend_pid() as pid")$pid, "\n")
  flush(stdout())
  invisible(readLines(input, n=1))
}
idle <- c(idle,held)
invisible(lapply(idle, dbDisconnect))
