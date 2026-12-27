import com.zaxxer.hikari.HikariConfig
import com.zaxxer.hikari.HikariDataSource

def config = new HikariConfig()
config.dataSource = Bridge.credentials(args[0])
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
