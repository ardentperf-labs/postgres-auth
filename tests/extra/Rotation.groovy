import com.zaxxer.hikari.*
def config = new HikariConfig()
config.jdbcUrl = new File(System.getenv('DATABASE_URL_FILE')).text
config.minimumIdle = 0
config.maximumPoolSize = 2
def pool = System.getenv('DIRECT') == 'yes' ? null : new HikariDataSource(config)
def input = System.in.newReader()
def held = (1..2).collect {
    def c = pool?.connection ?: java.sql.DriverManager.getConnection(config.jdbcUrl)
    def rs = c.createStatement().executeQuery('select pg_backend_pid()')
    rs.next()
    println rs.getInt(1)
    input.readLine()
    c
}
held.each { it.close() }
pool?.close()
