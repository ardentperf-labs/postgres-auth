set home $::env(NS_HOME)
cd $::env(NS_WORK)
set ::env(PGSSLMODE) verify-full
set ::env(PGSSLROOTCERT) root.crt
set password ""
if {$::env(METHOD) eq "cert"} {
    if {[info exists ::env(STABLE_CERT)]} {
        set stage client
    } else {
        set file [open stage]
        set stage [gets $file]
        close $file
    }
    set user reader
    set ::env(PGSSLCERT) "${stage}.crt"
    set ::env(PGSSLKEY) "${stage}.key"
} else {
    set file [open login]
    set user [gets $file]
    set password [gets $file]
    close $file
}
ns_section ns/parameters {
    ns_param home $home
    ns_param systemlog $::env(NS_WORK)/ns.log
    ns_param pidfile $::env(NS_WORK)/ns.pid
}
ns_section ns/servers { ns_param test "Postgres rotation" }
ns_section ns/server/test/modules { ns_param nsdb $home/bin/nsdb.so }
ns_section ns/db/drivers { ns_param postgres $home/bin/nsdbpg.so }
ns_section ns/db/pools { ns_param probe "Postgres" }
ns_section ns/db/pool/probe {
    ns_param driver postgres
    ns_param connections 2
    ns_param datasource 127.0.0.1:$::env(PORT):postgres
    ns_param user $user
    ns_param password $password
}
ns_section ns/server/test/db { ns_param pools probe }
ns_section ns/server/test/tcl { ns_param initfile $::env(NS_PROBE) }
