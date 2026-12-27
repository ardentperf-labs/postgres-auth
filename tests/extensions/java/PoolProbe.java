import com.mchange.v2.c3p0.DataSources;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import io.agroal.api.AgroalDataSource;
import io.agroal.api.configuration.supplier.AgroalDataSourceConfigurationSupplier;
import org.apache.commons.dbcp2.BasicDataSource;
import org.apache.commons.dbcp2.ConnectionFactory;
import org.postgresql.ds.PGConnectionPoolDataSource;
import org.postgresql.ds.PGPoolingDataSource;
import org.postgresql.ds.PGSimpleDataSource;

import javax.sql.DataSource;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.time.Duration;
import java.util.Map;
import java.util.Properties;

@SuppressWarnings("deprecation")
public final class PoolProbe {
    private static final String BASE_URL = "jdbc:postgresql://127.0.0.1:"
            + System.getenv("PORT") + "/postgres?sslmode=verify-full&sslrootcert=root.crt";
    private static final Object CREDENTIAL_SOURCE = new Object();

    static Properties currentCredentials(String method) throws IOException {
        var properties = new Properties();
        if (method.equals("cert")) {
            var keypair = Files.readAllLines(Path.of("keypair"));
            properties.setProperty("user", "reader");
            properties.setProperty("sslcert", keypair.get(0));
            properties.setProperty("sslkey", keypair.get(1));
        } else {
            var login = Files.readAllLines(Path.of("login"));
            properties.setProperty("user", login.get(0));
            properties.setProperty("password", login.get(1));
        }
        return properties;
    }

    static Connection connect(String method) throws SQLException {
        try {
            return DriverManager.getConnection(BASE_URL, currentCredentials(method));
        } catch (IOException error) {
            throw new SQLException("Could not read credentials", error);
        }
    }

    // The pool invokes this DataSource only when opening a physical connection.
    static final class CredentialDataSource extends PGSimpleDataSource {
        private final String method;

        CredentialDataSource(String method) {
            this.method = method;
        }

        @Override
        public Connection getConnection() throws SQLException {
            return connect(method);
        }
    }

    record Pool(DataSource source, AutoCloseable cleanup) implements AutoCloseable {
        @Override
        public void close() throws Exception {
            cleanup.close();
        }
    }

    static Pool agroal(String mode, String method) throws SQLException {
        var config = new AgroalDataSourceConfigurationSupplier();
        var pool = config.connectionPoolConfiguration();
        pool.maxSize(2).minSize(0).initialSize(0).acquisitionTimeout(Duration.ofSeconds(60));
        var factory = pool.connectionFactoryConfiguration();
        factory.jdbcUrl(BASE_URL);
        switch (mode) {
            case "app" -> factory.credential(CREDENTIAL_SOURCE).addSecurityProvider(credential -> {
                if (credential != CREDENTIAL_SOURCE) {
                    return null;
                }
                try {
                    return currentCredentials(method);
                } catch (IOException error) {
                    throw new UncheckedIOException(error);
                }
            });
            case "passfile" -> factory.jdbcUrl(BASE_URL + "&user=app");
            case "service" -> factory.jdbcUrl(BASE_URL + "&service=rotation");
            case "cert" -> factory.jdbcUrl(BASE_URL + "&user=reader&sslcert=client.crt&sslkey=client.pk8");
            default -> throw new IllegalArgumentException(mode);
        }
        var dataSource = AgroalDataSource.from(config);
        return new Pool(dataSource, dataSource);
    }

    static Pool callbackPool(String group, String method) throws SQLException {
        var credentials = new CredentialDataSource(method);
        return switch (group) {
            case "hikari" -> {
                var config = new HikariConfig();
                config.setDataSource(credentials);
                config.setMaximumPoolSize(2);
                config.setMinimumIdle(0);
                config.setInitializationFailTimeout(-1);
                var pool = new HikariDataSource(config);
                yield new Pool(pool, pool);
            }
            case "c3p0" -> {
                var pool = DataSources.pooledDataSource(credentials, Map.of(
                        "initialPoolSize", 0, "minPoolSize", 0, "maxPoolSize", 2,
                        "acquireIncrement", 1, "acquireRetryAttempts", 1, "checkoutTimeout", 10000));
                yield new Pool(pool, () -> DataSources.destroy(pool));
            }
            case "tomcat" -> {
                var pool = new org.apache.tomcat.jdbc.pool.DataSource();
                pool.setDataSource(credentials);
                pool.setInitialSize(0);
                pool.setMinIdle(0);
                pool.setMaxActive(2);
                pool.setMaxIdle(2);
                yield new Pool(pool, pool::close);
            }
            case "dbcp" -> {
                var pool = new BasicDataSource() {
                    @Override
                    protected ConnectionFactory createConnectionFactory() {
                        return credentials::getConnection;
                    }
                };
                pool.setMaxTotal(2);
                yield new Pool(pool, pool);
            }
            case "pgpool" -> {
                var pool = new PGPoolingDataSource() {
                    @Override
                    protected PGConnectionPoolDataSource createConnectionPool() {
                        return new PGConnectionPoolDataSource() {
                            @Override
                            public Connection getConnection() throws SQLException {
                                return credentials.getConnection();
                            }
                        };
                    }
                };
                pool.setDataSourceName("rotation");
                pool.setMaxConnections(2);
                yield new Pool(pool, pool::close);
            }
            default -> throw new IllegalArgumentException(group);
        };
    }

    static int backendPid(Connection connection) throws SQLException {
        try (var statement = connection.createStatement();
             var result = statement.executeQuery("SELECT pg_backend_pid()")) {
            result.next();
            return result.getInt(1);
        }
    }

    public static void main(String[] args) throws Exception {
        String group = args[0];
        String mode = args[1];
        String method = args[2];
        try (var input = new BufferedReader(new InputStreamReader(System.in));
             var pool = group.equals("agroal") ? agroal(mode, method) : callbackPool(group, method);
             var first = pool.source().getConnection()) {
            System.out.println(backendPid(first));
            if (input.readLine() == null) {
                return;
            }
            try (var second = pool.source().getConnection()) {
                System.out.println(backendPid(second));
                while (input.readLine() != null) {
                    // Keep both physical connections checked out for server-side verification.
                }
            }
        }
    }
}
