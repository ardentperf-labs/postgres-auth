import com.github.jasync.sql.db.*
import com.github.jasync.sql.db.postgresql.PostgreSQLConnectionBuilder
import com.github.jasync.sql.db.postgresql.pool.PostgreSQLConnectionFactory
import com.github.jasync.sql.db.postgresql.util.URLParser
import java.io.File
import java.util.concurrent.CompletableFuture

fun main(args: Array<String>) {
    val protocol = System.out
    System.setOut(System.err)
    val port = System.getenv("PORT").toInt()
    val tls = args[0] != "callback"
    val url = "postgresql://reader@127.0.0.1:$port/postgres?sslmode=verify-full" +
        "&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key"
    val config = ConnectionPoolConfigurationBuilder().apply {
        this.port = port
        host = "127.0.0.1"
        database = "postgres"
        username = if (tls) "reader" else "app"
        maxActiveConnections = 2
        ssl = if (tls) SSLConfiguration(SSLConfiguration.Mode.VerifyFull,
            File("root.crt"), File("client.crt"), File("client.key"))
        else SSLConfiguration(SSLConfiguration.Mode.VerifyFull, File("root.crt"))
        if (!tls) credentialsProvider = object : CredentialsProvider {
            override fun provide(): CompletableFuture<Credentials> {
                val login = File("login").readLines()
                return CompletableFuture.completedFuture(Credentials(login[0], login[1]))
            }
        }
    }
    val byUrl = args[0] == "uri"
    val direct = System.getenv("DIRECT") == "yes"
    val pool = if (direct) null else if (byUrl) PostgreSQLConnectionBuilder.createConnectionPool(url) { maxActiveConnections = 2 }
               else PostgreSQLConnectionBuilder.createConnectionPool(config)
    val factory = if (!direct) null else PostgreSQLConnectionFactory(
        if (byUrl) URLParser.parseOrDie(url) else config.build().connectionConfiguration)
    fun acquire() = (pool?.take() ?: factory!!.create()).get(15, java.util.concurrent.TimeUnit.SECONDS)
    fun report(c: Connection) {
        val result = c.sendQuery("select pg_backend_pid()").get()
        protocol.println(result.rows[0][0])
        readLine()
    }
    val a = acquire()
    report(a)
    try {
        val b = acquire()
        report(b)
        if (pool != null) pool.giveBack(b).get() else b.disconnect().get()
    } catch (e: Exception) {
        if (generateSequence<Throwable>(e) { it.cause }.none {
            it is java.security.cert.CertPathBuilderException ||
                it is java.security.cert.CertPathValidatorException }) throw e
        protocol.println("untrusted")
        readLine()
    } finally {
        if (pool == null) a.disconnect().get()
        else {
            pool.giveBack(a).get()
            pool.disconnect().get()
        }
    }
}
