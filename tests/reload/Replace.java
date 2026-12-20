import com.zaxxer.hikari.HikariDataSource;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Scanner;
import javax.sql.DataSource;

public class Replace {
    static DataSource open(String port, String kind) throws Exception {
        var pair = Files.readAllLines(Path.of("login"));
        var url = "jdbc:postgresql://127.0.0.1:" + port
            + "/postgres?sslmode=verify-full&sslrootcert=root.crt";
        if (kind.equals("tomcat")) {
            var pool = new org.apache.tomcat.jdbc.pool.DataSource();
            pool.setUrl(url);
            pool.setDriverClassName("org.postgresql.Driver");
            pool.setUsername(pair.get(0));
            pool.setPassword(pair.get(1));
            pool.setInitialSize(1);
            return pool;
        }
        if (kind.equals("dbcp")) {
            var pool = new org.apache.commons.dbcp2.BasicDataSource();
            pool.setUrl(url);
            pool.setUsername(pair.get(0));
            pool.setPassword(pair.get(1));
            return pool;
        }
        var pool = new HikariDataSource();
        pool.setJdbcUrl(url);
        pool.setUsername(pair.get(0));
        pool.setPassword(pair.get(1));
        pool.setMaximumPoolSize(1);
        return pool;
    }

    public static void main(String[] args) throws Exception {
        var signal = new Scanner(System.in);
        for (int i = 0; i < 2; i++) {
            var pool = open(args[0], args[1]);
            try (AutoCloseable close = pool instanceof org.apache.tomcat.jdbc.pool.DataSource t
                    ? t::close : (AutoCloseable) pool;
                 var c = pool.getConnection();
                 var s = c.createStatement();
                 var rows = s.executeQuery("select pg_backend_pid()")) {
                rows.next();
                System.out.println(rows.getInt(1));
                signal.nextLine();
            }
        }
    }
}
