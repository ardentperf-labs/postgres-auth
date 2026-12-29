import java.nio.file.*;
import java.sql.*;
import java.util.*;
import org.postgresql.ds.*;
import org.postgresql.ds.common.BaseDataSource;
import org.postgresql.xa.PGXADataSource;
import com.zaxxer.hikari.*;

class Managed {
    interface Source { Connection open() throws SQLException; }
    public static void main(String[] args) throws Exception {
        String method = args[0].replaceFirst("clear$", "");
        String url = Files.readString(Path.of("dsn"));
        Properties props = new Properties();
        try (var input = Files.newInputStream(Path.of("props"))) { props.load(input); }
        Source source;
        switch (method) {
            case "driver" -> source = () -> new org.postgresql.Driver().connect(url, props);
            case "manager" -> source = () -> DriverManager.getConnection(url, props);
            case "hikari" -> {
                var cfg = new HikariConfig();
                cfg.setJdbcUrl(url);
                cfg.setDataSourceProperties(props);
                cfg.setMaximumPoolSize(2);
                cfg.setMinimumIdle(0);
                cfg.setConnectionTimeout(2000);
                var pool = new HikariDataSource(cfg);
                source = pool::getConnection;
            }
            default -> {
                BaseDataSource ds = switch (method) {
                    case "xa", "xaset" -> new PGXADataSource();
                    case "cpds", "cpdsset" -> new PGConnectionPoolDataSource();
                    default -> new PGSimpleDataSource();
                };
                if (method.equals("setters") || method.endsWith("set")) {
                    ds.setServerNames(new String[]{"127.0.0.1"});
                    ds.setPortNumbers(new int[]{Integer.parseInt(args[1])});
                    ds.setDatabaseName("postgres");
                    ds.setSslMode("verify-full");
                } else {
                    ds.setURL(url);
                    if (args[0].endsWith("clear")) {
                        ds.setPassword(null);
                    }
                }
                for (String k : props.stringPropertyNames()) ds.setProperty(k, props.getProperty(k));
                source = switch (method) {
                    case "xa", "xaset" -> () -> ((PGXADataSource) ds).getXAConnection().getConnection();
                    case "cpds", "cpdsset" -> () -> ((PGConnectionPoolDataSource) ds).getPooledConnection().getConnection();
                    default -> ds::getConnection;
                };
            }
        }
        var in = new Scanner(System.in);
        var held = new ArrayList<Connection>();
        for (int i=0; i<2; i++) {
            Connection conn = source.open();
            held.add(conn);
            var result = conn.createStatement().executeQuery("select pg_backend_pid()");
            result.next();
            System.out.println(result.getInt(1));
            in.nextLine();
        }
        for (var conn : held) conn.close();
    }
}
