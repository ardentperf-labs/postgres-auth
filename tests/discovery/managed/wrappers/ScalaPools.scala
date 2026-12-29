import org.postgresql.ds.PGSimpleDataSource
import java.nio.file.{Files, Paths}
import slick.jdbc.JdbcBackend.Database
import com.typesafe.config.ConfigFactory
import scalikejdbc.{AuthenticatedDataSourceConnectionPool, DataSourceConnectionPool}

object ScalaPools extends App {
  val url = Files.readString(Paths.get("dsn"))
  val uri = new java.net.URI(url.drop(5))
  val props = uri.getQuery.split("&").map(_.split("=", 2)).map(x => x(0) -> x(1)).toMap
  val fields = props.map { case (k, v) => s"""$k = "$v"""" }.mkString("\n")
  val settings = args(0) match {
    case "alias" => s"""url="$url" """
    case "url" => s"""jdbcUrl="$url" """
    case "props" => s"""dataSourceClass="org.postgresql.ds.PGSimpleDataSource"
      properties { serverName="127.0.0.1", portNumber=${uri.getPort}, databaseName=postgres
      $fields
      }"""
    case "dsurl" => s"""dataSourceClass="org.postgresql.ds.PGSimpleDataSource"
      properties { url="$url" }"""
    case "plain" | "auth" => ""
  }
  val held = scala.collection.mutable.ArrayBuffer.empty[AutoCloseable]
  val open: () => java.sql.Connection = if (settings.nonEmpty) {
    val db = Database.forConfig("test", ConfigFactory.parseString(s"""test {
      connectionPool=HikariCP
      numThreads=2
      connectionTimeout=3000
      minimumIdle=0
      maximumPoolSize=2
      $settings
    }"""))
    held += db
    () => {
      val session = db.createSession()
      held += session
      session.conn
    }
  } else {
    val ds = new PGSimpleDataSource()
    ds.setServerNames(Array("127.0.0.1"))
    ds.setPortNumbers(Array(uri.getPort))
    ds.setDatabaseName("postgres")
    props.foreach { case (k, v) => ds.setProperty(k, v) }
    val pool = if (args(0) == "auth") new AuthenticatedDataSourceConnectionPool(
      ds, "app", Files.readString(Paths.get("loginfile")).trim.split(":").last
    ) else new DataSourceConnectionPool(ds)
    () => {
      val c = pool.borrow()
      held += c
      c
    }
  }
  try {
    for (_ <- 1 to 2) {
      println(Bridge.pid(open()))
      scala.io.StdIn.readLine()
    }
  } finally held.reverseIterator.foreach(_.close())
}
