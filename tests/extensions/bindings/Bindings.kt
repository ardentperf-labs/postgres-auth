import com.zaxxer.hikari.HikariConfig
import com.zaxxer.hikari.HikariDataSource

fun main(args: Array<String>) {
    val config = HikariConfig()
    val update = args[0] == "update"
    if (update) {
        config.jdbcUrl = Bridge.jdbcUrl()
        config.setCredentials(Bridge.currentLogin())
    } else {
        config.dataSource = Bridge.credentials(args[0])
    }
    config.minimumIdle = 0
    config.maximumPoolSize = 2
    config.initializationFailTimeout = -1
    val pool = HikariDataSource(config)
    try {
        val first = pool.connection
        try {
            println(Bridge.pid(first))
            if (readLine() == null) return
            if (update) pool.hikariConfigMXBean.setCredentials(Bridge.currentLogin())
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
