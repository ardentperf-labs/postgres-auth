library(DBI)
input <- file("stdin", "r")
while (length(readLines(input, n = 1))) {
  tryCatch({
    credentials <- readLines("input", warn = FALSE)
    db <- if (length(credentials) == 2) {
      dbConnect(odbc::odbc(), dsn = "rotation", uid = credentials[1], pwd = credentials[2])
    } else {
      dbConnect(odbc::odbc(), .connection_string = credentials)
    }
    pid <- dbGetQuery(db, "SELECT pg_backend_pid() as pid")[[1]]
    dbDisconnect(db)
    cat(pid, "\n")
  }, error = function(e) {
    if (!grepl("certificate verify failed", conditionMessage(e))) stop("connection failed")
    cat("untrusted\n")
  })
  flush(stdout())
}
