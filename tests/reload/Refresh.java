import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Scanner;
import javax.sql.DataSource;
import org.springframework.cloud.context.scope.refresh.RefreshScope;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.ScopedProxyMode;

public class Refresh {
    static String url;

    @Bean(destroyMethod = "close")
    @org.springframework.cloud.context.config.annotation.RefreshScope(proxyMode = ScopedProxyMode.INTERFACES)
    public DataSource pool() throws IOException {
        var login = Files.readAllLines(Path.of("login"));
        var config = new HikariConfig();
        config.setJdbcUrl(url);
        config.setUsername(login.get(0));
        config.setPassword(login.get(1));
        config.setMaximumPoolSize(1);
        return new HikariDataSource(config);
    }

    static void report(DataSource source) throws Exception {
        try (var c = source.getConnection(); var s = c.createStatement();
             var rows = s.executeQuery("select pg_backend_pid()")) {
            rows.next();
            System.out.println(rows.getInt(1));
        }
    }

    public static void main(String[] args) throws Exception {
        url = "jdbc:postgresql://127.0.0.1:" + args[0]
            + "/postgres?sslmode=verify-full&sslrootcert=root.crt";
        var signal = new Scanner(System.in);
        try (var context = new AnnotationConfigApplicationContext(RefreshScope.class, Refresh.class)) {
            var source = context.getBean(DataSource.class);
            report(source);
            signal.nextLine();
            // The harness signals after the new file arrives, without waiting for lease expiry.
            context.getBean(RefreshScope.class).refreshAll();
            report(source);
            signal.nextLine();
        }
    }
}
