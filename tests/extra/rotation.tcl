package require Pgtcl
set config [open $::env(DATABASE_URL_FILE) r]
set url [read $config]
close $config
for {set i 0} {$i < 2} {incr i} {
  set c [pg_connect -conninfo $url]
  lappend held $c
  pg_select $c "select pg_backend_pid() as pid" row { puts $row(pid) }
  flush stdout
  gets stdin
}
foreach c $held { pg_disconnect $c }
