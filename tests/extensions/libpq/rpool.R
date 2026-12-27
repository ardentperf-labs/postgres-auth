library(RPostgreSQL)
library(pool)

quote_connection <- function(value) {
  chars <- strsplit(value, "", fixed = TRUE)[[1]]
  escaped <- ifelse(chars %in% c("\\", "'"), paste0("\\", chars), chars)
  paste0("'", paste(escaped, collapse = ""), "'")
}

mode <- commandArgs(trailingOnly = TRUE)[1]
driver <- dbDriver("PostgreSQL")
connect <- function() {
  options <- paste("host=127.0.0.1 dbname=postgres sslmode=verify-full sslrootcert=root.crt port=",
                   quote_connection(Sys.getenv("PORT")), sep = "")
  if (mode == "cert") {
    stage <- readLines("stage", n = 1L)
    options <- paste(options, "user=reader",
                     paste0("sslcert=", quote_connection(paste0(stage, ".crt"))),
                     paste0("sslkey=", quote_connection(paste0(stage, ".key"))))
  } else {
    login <- readLines("login", n = 2L)
    options <- paste(options, paste0("user=", quote_connection(login[1])),
                     paste0("password=", quote_connection(login[2])))
  }
  dbConnect(driver, dbname = options)
}

db <- poolCreate(factory = connect, minSize = 0, maxSize = 2)
input <- file("stdin", "r")
held <- list()
for (i in 1:2) {
  held[[i]] <- poolCheckout(db)
  cat(dbGetQuery(held[[i]], "SELECT pg_backend_pid() AS pid")$pid, "\n", sep = "")
  flush(stdout())
  if (!length(readLines(input, n = 1L))) break
}
invisible(lapply(rev(held), poolReturn))
poolClose(db)
