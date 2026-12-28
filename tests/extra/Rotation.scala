import com.zaxxer.hikari.{HikariConfig,HikariDataSource}
object ScalaPool {
  def main(args: Array[String]): Unit = {
    val config = new HikariConfig()
    config.setJdbcUrl(java.nio.file.Files.readString(java.nio.file.Paths.get(sys.env("DATABASE_URL_FILE"))))
    config.setMinimumIdle(0)
    config.setMaximumPoolSize(2)
    val pool = if(sys.env("DIRECT") == "yes") None else Some(new HikariDataSource(config))
    val held = List.fill(2) {
      val c = pool.map(_.getConnection()).getOrElse(java.sql.DriverManager.getConnection(config.getJdbcUrl))
      val rs = c.createStatement().executeQuery("select pg_backend_pid()")
      rs.next()
      println(rs.getInt(1))
      scala.io.StdIn.readLine()
      c
    }
    held.foreach(_.close())
    pool.foreach(_.close())
  }
}
