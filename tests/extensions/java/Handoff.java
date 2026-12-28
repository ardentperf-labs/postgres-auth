import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.FutureTask;
import java.util.concurrent.atomic.AtomicReference;

// Research control only. The application decides when to publish and retire a pool.
public final class Handoff {
    static HikariDataSource open() throws Exception {
        var login = PoolProbe.currentCredentials("login");
        var config = new HikariConfig();
        config.setJdbcUrl(PoolProbe.BASE_URL);
        config.setUsername(login.getProperty("user"));
        config.setPassword(login.getProperty("password"));
        config.setMaximumPoolSize(2);
        config.setMinimumIdle(0);
        config.setInitializationFailTimeout(-1);
        config.setConnectionTimeout(3000);
        return new HikariDataSource(config);
    }

    static int checkout(HikariDataSource pool) throws SQLException {
        try (var connection = pool.getConnection()) {
            return PoolProbe.backendPid(connection);
        }
    }

    static int refresh(AtomicReference<HikariDataSource> current) throws Exception {
        var candidate = open();
        try {
            int verified = checkout(candidate);
            current.set(candidate);
            return verified;
        } catch (SQLException error) {
            candidate.close();
            for (Throwable cause = error; cause != null; cause = cause.getCause()) {
                if (cause instanceof SQLException sql && "28P01".equals(sql.getSQLState())) {
                    return -1;
                }
            }
            throw error;
        }
    }

    static String transaction(Connection connection) throws SQLException {
        try (var statement = connection.createStatement();
             var result = statement.executeQuery("SELECT pg_backend_pid(), pg_current_xact_id()")) {
            result.next();
            return result.getInt(1) + " " + result.getString(2);
        }
    }

    public static void main(String[] args) throws Exception {
        var input = new BufferedReader(new InputStreamReader(System.in));
        try (var original = open()) {
            var current = new AtomicReference<>(original);
            try (var held = original.getConnection()) {
                held.setAutoCommit(false);
                System.out.println(transaction(held));
                String command;
                while ((command = input.readLine()) != null && !command.equals("return")) {
                    int verified = 0;
                    if (command.equals("refresh")) {
                        var job = new FutureTask<>(() -> refresh(current));
                        Thread.startVirtualThread(job);
                        verified = job.get();
                    }
                    System.out.println(verified + " " + checkout(current.get()) + " "
                            + checkout(original) + " " + transaction(held));
                }
                held.commit();
            }
            // The worker returns its original lease before either pool closes.
            System.out.println("returned");
            input.readLine();
            if (current.get() != original) current.get().close();
        }
    }
}
