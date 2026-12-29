object Jvm extends App {
  val config = if (Set("app", "checkout")(args(1))) null else args(0) match {
    case "hikari" => new com.zaxxer.hikari.HikariDataSource()
    case "dbcp" => new org.apache.commons.dbcp2.BasicDataSource()
    case "c3p0" => new com.mchange.v2.c3p0.ComboPooledDataSource()
    case "tomcat" => new org.apache.tomcat.jdbc.pool.DataSource()
    case "pgpool" => new org.postgresql.ds.PGPoolingDataSource()
    case "agroal" => new io.agroal.api.configuration.supplier.AgroalDataSourceConfigurationSupplier()
  }
  val pool = new Pools(args, config)
  def open() = if (pool.checkout) {
    val login = Bridge.currentLogin()
    pool.source.getConnection(login.getUsername, login.getPassword)
  } else pool.source.getConnection()
  try {
    val a = open()
    try {
      Pools.report(a)
      val b = open()
      try Pools.report(b) finally b.close()
    } finally a.close()
  } finally pool.close()
}
