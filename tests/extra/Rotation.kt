import com.zaxxer.hikari.HikariConfig
import com.zaxxer.hikari.HikariDataSource
import java.sql.Connection

fun report(c: Connection) {
    val rs = c.createStatement().executeQuery("select pg_backend_pid()")
    rs.next()
    println(rs.getInt(1))
    readLine()
}

fun main() {
    val config = HikariConfig()
    config.jdbcUrl = java.io.File(System.getenv("DATABASE_URL_FILE")).readText()
    config.minimumIdle = 0
    config.maximumPoolSize = 2
    val pool = if (System.getenv("DIRECT") == "yes") null else HikariDataSource(config)
    fun connect() = pool?.connection ?: java.sql.DriverManager.getConnection(config.jdbcUrl)
    val first = connect()
    report(first)
    val second = connect()
    report(second)
    first.close()
    second.close()
    pool?.close()
}
