set home $::env(NS_HOME)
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
    ns_param datasource 127.0.0.1:$::env(PGPORT):postgres
}
ns_section ns/server/test/db { ns_param pools probe }
ns_section ns/server/test/tcl { ns_param initfile $::env(NS_PROBE) }
