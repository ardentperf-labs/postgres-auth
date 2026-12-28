import com.zaxxer.hikari.{HikariConfig, HikariDataSource}

object ScalaBindings {
  def main(args: Array[String]): Unit = {
    val config = new HikariConfig()
    val update = args(0) == "update"
    if (update) {
      config.setJdbcUrl(Bridge.jdbcUrl())
      config.setCredentials(Bridge.currentLogin())
    } else config.setDataSource(Bridge.credentials(args(0)))
    config.setMinimumIdle(0)
    config.setMaximumPoolSize(2)
    config.setInitializationFailTimeout(-1)
    val pool = new HikariDataSource(config)
    try {
      val first = pool.getConnection()
      try {
        println(Bridge.pid(first))
        if (scala.io.StdIn.readLine() != null) {
          if (update) pool.getHikariConfigMXBean().setCredentials(Bridge.currentLogin())
          val second = pool.getConnection()
          try {
            println(Bridge.pid(second))
            scala.io.StdIn.readLine()
          } finally second.close()
        }
      } finally first.close()
    } finally pool.close()
  }
}
