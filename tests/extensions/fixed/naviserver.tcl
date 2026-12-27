source $::env(NS_HOME)/bin/init.tcl
ns_atstartup {
    ns_thread create -detached {
        cd $::env(NS_WORK)
        set first [ns_db gethandle probe]
        puts [ns_set get [ns_db 1row $first {select pg_backend_pid() as pid}] pid]
        flush stdout
        if {[gets stdin line] >= 0} {
            set worker [ns_thread create {
                cd $::env(NS_WORK)
                if {[catch {ns_db gethandle probe} second]} {
                    puts rejected
                    flush stdout
                    gets stdin
                    return
                }
                puts [ns_set get [ns_db 1row $second {select pg_backend_pid() as pid}] pid]
                flush stdout
                gets stdin
                ns_db releasehandle $second
            }]
            ns_thread wait $worker
        }
        ns_db releasehandle $first
        exit 0
    }
}
