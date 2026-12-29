import com.github.jasync.sql.db.*
import com.github.jasync.sql.db.postgresql.PostgreSQLConnectionBuilder
import com.github.jasync.sql.db.postgresql.pool.PostgreSQLConnectionFactory
import com.github.jasync.sql.db.postgresql.util.URLParser
import java.io.File

fun main(args: Array<String>) {
    val protocol = System.out
    System.setOut(System.err)
    val url = File("dsn").readText()
    val config = ConnectionPoolConfigurationBuilder().apply {
        port = System.getenv("PORT").toInt()
        host = "127.0.0.1"
        database = "postgres"
        username = "app"
        maxActiveConnections = 2
        ssl = SSLConfiguration(SSLConfiguration.Mode.VerifyFull, File("root.crt"))
        if (args[0] == "field") password = File("secret").readText().trim()
    }
    val byUrl = args[0] == "uri"
    val connection = if (System.getenv("DIRECT") == "yes") {
        val options = if (byUrl) URLParser.parseOrDie(url) else config.build().connectionConfiguration
        PostgreSQLConnectionFactory(options).create().get()
    } else {
        val pool = if (byUrl) PostgreSQLConnectionBuilder.createConnectionPool(url) { maxActiveConnections = 2 }
                   else PostgreSQLConnectionBuilder.createConnectionPool(config)
        pool.take().get()
    }
    protocol.println(connection.sendQuery("select pg_backend_pid()").get().rows[0][0])
    readLine()
}
