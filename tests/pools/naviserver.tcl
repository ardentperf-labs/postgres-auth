source $::env(NS_HOME)/bin/init.tcl
ns_atstartup {
  ns_thread create -detached {
    cd $::env(NS_WORK)
    set first [ns_db gethandle probe]
    puts [ns_set get [ns_db 1row $first {select pg_backend_pid() as pid}] pid]
    flush stdout
    gets stdin
    # A thread may only check out handles from the same pool once.
    set worker [ns_thread create {
        cd $::env(NS_WORK)
        set second [ns_db gethandle probe]
        puts [ns_set get [ns_db 1row $second {select pg_backend_pid() as pid}] pid]
        flush stdout
        gets stdin
        ns_db releasehandle $second
    }]
    ns_thread wait $worker
    ns_db releasehandle $first
    exit 0
  }
}
