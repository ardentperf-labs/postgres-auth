import com.zaxxer.hikari.HikariDataSource
import java.io.File
import java.sql.Connection
import java.sql.DriverManager
import org.jetbrains.exposed.v1.jdbc.Database

fun main(args: Array<String>) {
    val url = File("dsn").readText()
    val pool = if (args[0] == "ds") HikariDataSource().apply {
        jdbcUrl = url
        minimumIdle = 0
        maximumPoolSize = 2
    } else null
    val db = when (args[0]) {
        "url" -> Database.connect(url)
        "ds" -> Database.connect(pool!!)
        "factory" -> Database.connect(getNewConnection = { DriverManager.getConnection(url) })
        else -> error(args[0])
    }
    val held = mutableListOf<Connection>()
    try {
        repeat(2) {
            val c = db.connector().connection as Connection
            held.add(c)
            println(Bridge.pid(c))
            readLine()
        }
    } finally {
        held.forEach { it.close() }
        pool?.close()
    }
}
