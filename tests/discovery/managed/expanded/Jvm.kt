fun main(args: Array<String>) {
    val config = if (args[1] in listOf("app", "checkout")) null else when (args[0]) {
        "hikari" -> com.zaxxer.hikari.HikariDataSource()
        "dbcp" -> org.apache.commons.dbcp2.BasicDataSource()
        "c3p0" -> com.mchange.v2.c3p0.ComboPooledDataSource()
        "tomcat" -> org.apache.tomcat.jdbc.pool.DataSource()
        "pgpool" -> org.postgresql.ds.PGPoolingDataSource()
        "agroal" -> io.agroal.api.configuration.supplier.AgroalDataSourceConfigurationSupplier()
        else -> error(args[0])
    }
    val pool = Pools(args, config)
    fun open() = if (pool.checkout) {
        val login = Bridge.currentLogin()
        pool.source.getConnection(login.username, login.password)
    } else pool.source.connection
    try {
        val a = open()
        try {
            Pools.report(a)
            val b = open()
            try { Pools.report(b) } finally { b.close() }
        } finally { a.close() }
    } finally { pool.close() }
}
