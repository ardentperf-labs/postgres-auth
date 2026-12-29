import com.mchange.v2.c3p0.ComboPooledDataSource;
import com.zaxxer.hikari.HikariDataSource;
import io.agroal.api.AgroalDataSource;
import io.agroal.api.configuration.supplier.AgroalDataSourceConfigurationSupplier;
import java.nio.file.*;
import java.sql.Connection;
import javax.sql.DataSource;
import org.apache.commons.dbcp2.BasicDataSource;
import org.postgresql.ds.PGPoolingDataSource;

// Share the Java suite's credential source and pool settings. Each binding
// supplies its own pool object and performs both checkouts.
@SuppressWarnings("deprecation")
public final class Pools implements AutoCloseable {
    private final PoolProbe.Pool pool;
    public final DataSource source;
    public final boolean checkout;

    public Pools(String[] args, Object config) throws Exception {
        String group = args[0], mode = args[1];
        checkout = mode.equals("checkout");
        if (checkout || mode.equals("app")) {
            pool = PoolProbe.pool(group, mode, args[2]);
        } else {
            String url = switch (mode) {
                case "provider" -> PoolProbe.BASE_URL;
                case "plugin" -> PoolProbe.BASE_URL + "&user=app&authenticationPluginClassName=Rotation$FilePassword";
                default -> Files.readString(Path.of("dsn"));
            };
            pool = configure(config, url, mode);
        }
        source = pool.source();
    }

    static PoolProbe.Pool configure(Object config, String url, String mode) throws Exception {
        return switch (config) {
            case HikariDataSource p -> {
                p.setMinimumIdle(0);
                p.setMaximumPoolSize(2);
                p.setConnectionTimeout(4000);
                if (mode.equals("provider")) p.setCredentialsProvider(Rotation::login);
                p.setJdbcUrl(url);
                yield new PoolProbe.Pool(p, p);
            }
            case BasicDataSource p -> {
                p.setUrl(url);
                yield new PoolProbe.Pool(p, p);
            }
            case ComboPooledDataSource p -> {
                p.setInitialPoolSize(0);
                p.setMinPoolSize(0);
                p.setMaxPoolSize(2);
                p.setAcquireIncrement(1);
                p.setAcquireRetryAttempts(1);
                p.setCheckoutTimeout(5000);
                p.setJdbcUrl(url);
                yield new PoolProbe.Pool(p, p);
            }
            case org.apache.tomcat.jdbc.pool.DataSource p -> {
                p.setDriverClassName("org.postgresql.Driver");
                p.setInitialSize(0);
                p.setMinIdle(0);
                p.setMaxActive(2);
                p.setUrl(url);
                yield new PoolProbe.Pool(p, p::close);
            }
            case PGPoolingDataSource p -> {
                p.setDataSourceName("rotation");
                p.setMaxConnections(2);
                if (mode.equals("fields")) {
                    var props = org.postgresql.Driver.parseURL(url, null);
                    p.setServerNames(new String[]{"127.0.0.1"});
                    p.setPortNumbers(new int[]{Integer.parseInt(props.getProperty("PGPORT"))});
                    p.setDatabaseName("postgres");
                    p.setUser("app");
                    p.setSslMode("verify-full");
                    p.setSslRootCert("root.crt");
                } else p.setURL(url);
                yield new PoolProbe.Pool(p, p::close);
            }
            case AgroalDataSourceConfigurationSupplier cfg -> {
                var options = cfg.connectionPoolConfiguration();
                options.maxSize(2).initialSize(0).minSize(0);
                options.connectionFactoryConfiguration().jdbcUrl(url);
                var p = AgroalDataSource.from(cfg);
                yield new PoolProbe.Pool(p, p);
            }
            default -> throw new IllegalArgumentException(mode);
        };
    }

    private static final java.io.BufferedReader input = new java.io.BufferedReader(new java.io.InputStreamReader(System.in));
    public static void report(Connection c) throws Exception {
        System.out.println(PoolProbe.backendPid(c));
        System.out.flush();
        input.readLine();
    }

    public void close() throws Exception { pool.close(); }
}
