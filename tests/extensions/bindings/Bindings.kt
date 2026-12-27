import com.zaxxer.hikari.HikariConfig
import com.zaxxer.hikari.HikariDataSource

fun main(args: Array<String>) {
    val config = HikariConfig()
    config.dataSource = Bridge.credentials(args[0])
    config.minimumIdle = 0
    config.maximumPoolSize = 2
    config.initializationFailTimeout = -1
    val pool = HikariDataSource(config)
    try {
        val first = pool.connection
        try {
            println(Bridge.pid(first))
            if (readLine() == null) return
            val second = pool.connection
            try {
                println(Bridge.pid(second))
                readLine()
            } finally {
                second.close()
            }
        } finally {
            first.close()
        }
    } finally {
        pool.close()
    }
}
