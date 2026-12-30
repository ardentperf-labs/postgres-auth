import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import javax.sql.DataSource;
import org.apache.commons.dbcp2.datasources.InstanceKeyDataSource;
import org.apache.commons.dbcp2.datasources.PerUserPoolDataSource;
import org.apache.commons.dbcp2.datasources.SharedPoolDataSource;
import org.postgresql.ds.PGConnectionPoolDataSource;

public final class Checkout {
    public interface Borrow {
        Connection open(DataSource ds, String user, String password) throws Exception;
    }

    private static InstanceKeyDataSource pool(String kind, String route) throws Exception {
        var pg = new PGConnectionPoolDataSource();
        pg.setServerNames(new String[]{"127.0.0.1"});
        pg.setPortNumbers(new int[]{Integer.parseInt(System.getenv("PORT"))});
        pg.setDatabaseName("postgres");
        pg.setSslMode("verify-full");
        pg.setSslRootCert("root.crt");
        switch (route) {
            case "service" -> pg.setProperty("service", "rotation");
            case "passfile" -> pg.setUser("app");
            case "cert", "trust" -> {
                pg.setUser("reader");
                pg.setSslCert("client.crt");
                pg.setSslKey("client.pk8");
            }
        }
        InstanceKeyDataSource ds;
        if (kind.equals("shared")) {
            var shared = new SharedPoolDataSource();
            shared.setMaxTotal(2);
            ds = shared;
        } else {
            ds = new PerUserPoolDataSource();
        }
        ds.setDefaultMaxTotal(2);
        ds.setConnectionPoolDataSource(pg);
        return ds;
    }

    private static Connection open(DataSource ds, String route, Borrow borrow) throws Exception {
        if (!route.equals("checkout")) return borrow.open(ds, null, null);
        var login = Files.readAllLines(Path.of("login"));
        return borrow.open(ds, login.get(0), login.get(1));
    }

    private static int pid(Connection c) throws Exception {
        try (var s = c.createStatement(); var rs = s.executeQuery("select pg_backend_pid()")) {
            rs.next();
            return rs.getInt(1);
        }
    }

    public static void run(String[] args, Borrow borrow) throws Exception {
        String route = args[1];
        var input = new BufferedReader(new InputStreamReader(System.in));
        try (var ds = pool(args[0], route)) {
            if (args.length == 3) {
                // The parent inspects idle sessions only after close() returns.
                while (input.readLine() != null) {
                    int backend;
                    try (var c = open(ds, route, borrow)) { backend = pid(c); }
                    System.out.println(backend);
                }
                return;
            }
            try (var first = open(ds, route, borrow)) {
                System.out.println(pid(first));
                input.readLine();
                try (var second = open(ds, route, borrow)) {
                    System.out.println(pid(second));
                    input.readLine();
                } catch (Exception e) {
                    if (route.equals("trust")) {
                        for (Throwable cause = e; cause != null; cause = cause.getCause()) {
                            if (cause instanceof java.security.cert.CertPathBuilderException) {
                                System.out.println("untrusted");
                                input.readLine();
                                return;
                            }
                        }
                    }
                    throw e;
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        run(args, (ds, user, pass) -> user == null ? ds.getConnection() : ds.getConnection(user, pass));
    }
}
