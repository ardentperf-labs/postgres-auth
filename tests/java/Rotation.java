import com.mchange.v2.c3p0.ComboPooledDataSource;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import org.apache.commons.dbcp2.BasicDataSource;
import javax.sql.DataSource;
import java.sql.*;
import java.util.Scanner;

class Rotation {
    static int pid(Connection c) throws SQLException {
        try (var s=c.createStatement(); var rs=s.executeQuery("select pg_backend_pid()")) {
            rs.next();
            return rs.getInt(1);
        }
    }
    public static void main(String[] args) throws Exception {
        var in = new Scanner(System.in);
        String port = args[1];
        String url;
        if (args[0].endsWith("cert")) {
            // snippet jdbc-cert
            url = "jdbc:postgresql://127.0.0.1:" + port + "/postgres"
                + "?user=reader&sslmode=verify-full&sslrootcert=root.crt"
                + "&sslcert=client.crt&sslkey=client.pk8";
            // end
        } else if (args[0].endsWith("service")) {
            // snippet jdbc-service
            url = "jdbc:postgresql://127.0.0.1:" + port + "/postgres"
                + "?service=rotation&sslmode=verify-full&sslrootcert=root.crt";
            // end
        } else if (args[0].endsWith("static")) {
            // snippet jdbc-static
            url = "jdbc:postgresql://127.0.0.1:" + port + "/postgres"
                + "?user=app&sslmode=verify-full&sslrootcert=root.crt"
                + "&password=" + java.net.URLEncoder.encode(java.nio.file.Files.readString(
                    java.nio.file.Path.of("secret")).strip(), java.nio.charset.StandardCharsets.UTF_8);
            // end
        } else {
            // snippet jdbc-pass
            url = "jdbc:postgresql://127.0.0.1:" + port + "/postgres"
                + "?user=app&sslmode=verify-full&sslrootcert=root.crt";
            // end
        }
        if (System.getenv("KEYPAIR") != null)
            url += "&sslcert=client.crt&sslkey=client.pk8";
        DataSource pool;
        if ("yes".equals(System.getenv("DIRECT"))) {
            pool = null;
        } else if (args[0].startsWith("hikari")) {
            var config = new HikariConfig();
            config.setJdbcUrl(url);
            config.setMaximumPoolSize(2);
            config.setMinimumIdle(0);
            config.setConnectionTimeout(3000);
            pool = new HikariDataSource(config);
        } else if (args[0].startsWith("c3p0")) {
            // Acquire only the connection under test, with no spare before rotation.
            var config = new ComboPooledDataSource();
            config.setJdbcUrl(url);
            config.setInitialPoolSize(0);
            config.setMinPoolSize(0);
            config.setMaxPoolSize(2);
            config.setAcquireIncrement(1);
            config.setAcquireRetryAttempts(1);
            pool = config;
        } else if (args[0].startsWith("tomcat")) {
            var config = new org.apache.tomcat.jdbc.pool.DataSource();
            config.setUrl(url);
            config.setDriverClassName("org.postgresql.Driver");
            config.setInitialSize(0);
            config.setMinIdle(0);
            config.setMaxActive(2);
            config.setMaxIdle(2);
            pool = config;
        } else if (args[0].startsWith("dbcp")) {
            var config = new BasicDataSource();
            config.setUrl(url);
            config.setMaxTotal(2);
            pool = config;
        } else {
            throw new IllegalArgumentException(args[0]);
        }
        // Tomcat exposes close() without implementing AutoCloseable.
        try (AutoCloseable close = pool instanceof org.apache.tomcat.jdbc.pool.DataSource t
                ? t::close : (AutoCloseable) pool;
             var first = pool == null ? DriverManager.getConnection(url) : pool.getConnection()) {
            System.out.println(pid(first));
            in.nextLine();
            try (var second = pool == null ? DriverManager.getConnection(url) : pool.getConnection()) {
                System.out.println(pid(second));
                in.nextLine();
            } catch (SQLException e) {
                Throwable cause = e;
                while (cause.getCause() != null) cause = cause.getCause();
                if (!(cause instanceof SQLException sql) || !"28P01".equals(sql.getSQLState())) throw e;
                System.out.println("rejected");
                in.nextLine();
            }
        }
    }
}
