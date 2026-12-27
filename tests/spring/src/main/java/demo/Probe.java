package demo;

import java.sql.Connection;
import java.util.Scanner;
import javax.sql.DataSource;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

// The application only queries Postgres. Spring Boot supplies the DataSource.
@SpringBootApplication
public class Probe {
    static void report(Connection connection) throws Exception {
        try (var query = connection.createStatement();
             var rows = query.executeQuery("select pg_backend_pid()")) {
            rows.next();
            System.out.println(rows.getInt(1));
        }
    }

    public static void main(String[] args) throws Exception {
        var signal = new Scanner(System.in);
        try (var app = SpringApplication.run(Probe.class, args)) {
            var db = app.getBean(DataSource.class);
            System.out.println(app.getEnvironment().getProperty("local.server.port"));
            try (var first = db.getConnection()) {
                report(first);
                signal.nextLine();
                try (var second = db.getConnection()) {
                    report(second);
                    signal.nextLine();
                }
            }
        }
    }
}
