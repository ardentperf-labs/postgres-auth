import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import org.postgresql.ds.PGPoolingDataSource;
import javax.sql.DataSource;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.*;
import java.util.Properties;
import java.util.Scanner;

public class NativeJdbcCheck {
    private static void report(Connection conn) throws SQLException {
        try (var s = conn.createStatement();
             var r = s.executeQuery("SELECT pg_backend_pid()")) {
            r.next();
            System.out.println(r.getInt(1));
        }
    }

    @SuppressWarnings("deprecation") // Exercise the pool embedded in legacy pgJDBC apps.
    public static void main(String[] args) throws Exception {
        String mode = args[0];
        String login = mode.contains("service-") ? "service=orders" : "user=app";
        String url = "jdbc:postgresql://127.0.0.1:" + args[1]
            + "/postgres?" + login + "&sslmode=verify-full&sslrootcert=root.crt";
        var props = new Properties();
        if (mode.equals("blank")) props.setProperty("password", "");
        if (mode.equals("value") || mode.equals("override")) {
            props.setProperty("password", Files.readString(Path.of("secret")));
        }
        if (mode.equals("override")) url += "&password=wrong-url-value";
        var cfg = new HikariConfig();
        cfg.setJdbcUrl(url);
        cfg.setMinimumIdle(0);
        cfg.setMaximumPoolSize(2);
        cfg.setConnectionTimeout(2000);
        if (mode.equals("hikari-value")) cfg.setPassword(Files.readString(Path.of("secret")));
        var input = new Scanner(System.in);
        boolean clearPassword = mode.startsWith("pgpool-clear-");
        var legacy = mode.startsWith("pgpool-") ? new PGPoolingDataSource() : null;
        if (legacy != null) {
            legacy.setMaxConnections(clearPassword ? 3 : 2);
            if (mode.equals("pgpool-fields-path")) {
                legacy.setServerNames(new String[]{"127.0.0.1"});
                legacy.setPortNumbers(new int[]{Integer.parseInt(args[1])});
                legacy.setDatabaseName("postgres");
                legacy.setUser("app");
                legacy.setSslMode("verify-full");
                legacy.setSslRootCert("root.crt");
            } else {
                legacy.setURL(url);
                if (clearPassword) {
                    legacy.setPassword(null);
                }
            }
            // Register only after configuration, since other callers can look it up by name.
            legacy.setDataSourceName("orders");
        }
        try (var hikari = mode.startsWith("hikari") ? new HikariDataSource(cfg) : null) {
            test(hikari != null ? hikari : legacy, url, props, input, clearPassword);
        } catch (SQLException failure) {
            System.out.println("SQL:" + failure.getSQLState());
        } finally {
            if (legacy != null) legacy.close();
        }
    }

    private static void test(DataSource pool, String url, Properties props, Scanner input, boolean rotateAgain)
            throws SQLException {
        try (var first = pool == null ? DriverManager.getConnection(url, props) : pool.getConnection()) {
            report(first);
            input.nextLine();
            try (var next = pool == null ? DriverManager.getConnection(url, props) : pool.getConnection()) {
                report(next);
                input.nextLine();
                if (rotateAgain) {
                    try (var third = pool.getConnection()) {
                        report(third);
                        input.nextLine();
                    }
                }
            }
        }
    }
}
