package require Pgtcl
for {set i 0} {$i < 2} {incr i} {
  set c [pg_connect -conninfo $::env(DATABASE_URL)]
  lappend held $c
  pg_select $c "select pg_backend_pid() as pid" row { puts $row(pid) }
  flush stdout
  gets stdin
}
foreach c $held { pg_disconnect $c }
