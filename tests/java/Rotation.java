import com.mchange.v2.c3p0.ComboPooledDataSource;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.util.Credentials;
import java.nio.file.Files;
import java.nio.file.Path;
import org.postgresql.plugin.AuthenticationPlugin;
import org.postgresql.plugin.AuthenticationRequestType;
import org.apache.commons.dbcp2.BasicDataSource;
import javax.sql.DataSource;
import java.sql.*;
import java.util.Scanner;

public class Rotation {
    // snippet jdbc-plugin
    public static class FilePassword implements AuthenticationPlugin {
        public char[] getPassword(AuthenticationRequestType type) {
            try {
                return Files.readString(Path.of("secret")).stripTrailing().toCharArray();
            } catch (java.io.IOException e) {
                throw new java.io.UncheckedIOException(e);
            }
        }
    }
    // end
    // snippet jdbc-login
    static Credentials login() {
        try {
            var lines = Files.readAllLines(Path.of("login"));
            return Credentials.of(lines.get(0), lines.get(1));
        } catch (java.io.IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
    }
    // end
    static Connection connect(DataSource pool, String url, String mode) throws SQLException {
        if (pool != null) return pool.getConnection();
        if (mode.equals("jdbc-login")) {
            // snippet jdbc-connect
            var current = login();
            return DriverManager.getConnection(url, current.getUsername(), current.getPassword());
            // end
        }
        return DriverManager.getConnection(url);
    }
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
        String mode = args[0];
        String base = "jdbc:postgresql://127.0.0.1:" + port
            + "/postgres?sslmode=verify-full&sslrootcert=root.crt";
        if (mode.endsWith("-plugin")) {
            // snippet plugin-url
            url = base + "&user=" + login().getUsername()
                + "&authenticationPluginClassName=Rotation$FilePassword";
            // end
        } else if (mode.equals("hikari-provider") || mode.equals("hikari-update") || mode.equals("jdbc-login")) {
            url = base;
        } else if (args[0].endsWith("cert")) {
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
            if (mode.equals("hikari-provider")) {
                // snippet hikari-provider
                config.setCredentialsProvider(Rotation::login);
                // end
            }
            if (mode.equals("hikari-update")) config.setCredentials(login());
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
             var first = connect(pool, url, mode)) {
            System.out.println(pid(first));
            in.nextLine();
            if (mode.equals("hikari-update")) {
                // snippet hikari-update
                ((HikariDataSource) pool).getHikariConfigMXBean().setCredentials(login());
                // end
            }
            try (var second = connect(pool, url, mode)) {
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
