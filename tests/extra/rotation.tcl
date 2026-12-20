package require Pgtcl
set idle {}
proc borrow {} {
  global idle
  if {[llength $idle] == 0} {
    return [pg_connect -conninfo $::env(DATABASE_URL)]
  }
  set c [lindex $idle end]
  set idle [lrange $idle 0 end-1]
  return $c
}
for {set i 0} {$i < 2} {incr i} {
  if {$::env(DIRECT) eq "yes"} {
    set c [pg_connect -conninfo $::env(DATABASE_URL)]
  } else { set c [borrow] }
  lappend held $c
  pg_select $c "select pg_backend_pid() as pid" row { puts $row(pid) }
  flush stdout
  gets stdin
}
lappend idle {*}$held
foreach c $idle {pg_disconnect $c}
