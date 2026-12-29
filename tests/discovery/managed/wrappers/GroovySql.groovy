import groovy.sql.Sql
import com.zaxxer.hikari.HikariDataSource

def url = new File('dsn').text
def pid = { it.firstRow('select pg_backend_pid() as pid').pid }
def input = System.in.newReader()
def report = { id ->
    println id
    System.out.flush()
    input.readLine()
}
if (args[0] == 'new') {
    def a = Sql.newInstance(url)
    report(pid(a))
    def b = Sql.newInstance(url)
    report(pid(b))
    b.close()
    a.close()
    return
}
def ds = new HikariDataSource()
ds.jdbcUrl = url
ds.maximumPoolSize = 2
ds.minimumIdle = 0
def sql = new Sql(ds)
def id
sql.cacheConnection {
    id = pid(sql)
    report(id)
    assert pid(sql) == id
}
// Keep the original physical session busy when the same Sql enters its next scope.
def held = ds.connection
assert Bridge.pid(held) == id
sql.cacheConnection {
    def second = pid(sql)
    assert second != id
    report(second)
}
held.close()
ds.close()
