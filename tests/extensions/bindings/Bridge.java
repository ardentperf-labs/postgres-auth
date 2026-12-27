import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class Bridge {
    private Bridge() {}

    public static DataSource credentials(String method) {
        return new PoolProbe.CredentialDataSource(method);
    }

    public static int pid(Connection connection) throws SQLException {
        return PoolProbe.backendPid(connection);
    }
}
