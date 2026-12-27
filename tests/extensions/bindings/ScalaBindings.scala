import com.zaxxer.hikari.{HikariConfig, HikariDataSource}

object ScalaBindings {
  def main(args: Array[String]): Unit = {
    val config = new HikariConfig()
    config.setDataSource(Bridge.credentials(args(0)))
    config.setMinimumIdle(0)
    config.setMaximumPoolSize(2)
    config.setInitializationFailTimeout(-1)
    val pool = new HikariDataSource(config)
    try {
      val first = pool.getConnection()
      try {
        println(Bridge.pid(first))
        if (scala.io.StdIn.readLine() != null) {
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
