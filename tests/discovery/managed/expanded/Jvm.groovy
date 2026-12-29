def types = [hikari: com.zaxxer.hikari.HikariDataSource,
             dbcp: org.apache.commons.dbcp2.BasicDataSource,
             c3p0: com.mchange.v2.c3p0.ComboPooledDataSource,
             tomcat: org.apache.tomcat.jdbc.pool.DataSource,
             pgpool: org.postgresql.ds.PGPoolingDataSource,
             agroal: io.agroal.api.configuration.supplier.AgroalDataSourceConfigurationSupplier]
def config = args[1] in ['app', 'checkout'] ? null : types[args[0]].newInstance()
def pool = new Pools(args, config)
def open = {
    if (!pool.checkout) return pool.source.getConnection()
    def login = Bridge.currentLogin()
    pool.source.getConnection(login.username, login.password)
}
try {
    def a = open()
    try {
        Pools.report(a)
        def b = open()
        try { Pools.report(b) } finally { b.close() }
    } finally { a.close() }
} finally { pool.close() }
