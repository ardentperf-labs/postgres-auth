import com.zaxxer.hikari.HikariConfig
import com.zaxxer.hikari.HikariDataSource

def config = new HikariConfig()
def update = args[0] == "update"
if (update) {
    config.jdbcUrl = Bridge.jdbcUrl()
    config.setCredentials(Bridge.currentLogin())
} else {
    config.dataSource = Bridge.credentials(args[0])
}
config.minimumIdle = 0
config.maximumPoolSize = 2
config.initializationFailTimeout = -1
def input = System.in.newReader()
def pool = new HikariDataSource(config)
try {
    def first = pool.connection
    try {
        println Bridge.pid(first)
        if (input.readLine() != null) {
            if (update) pool.getHikariConfigMXBean().setCredentials(Bridge.currentLogin())
            def second = pool.connection
            try {
                println Bridge.pid(second)
                input.readLine()
            } finally {
                second.close()
            }
        }
    } finally {
        first.close()
    }
} finally {
    pool.close()
}
