import com.zaxxer.hikari.util.Credentials;
import java.io.IOException;
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class Bridge {
    private Bridge() {}

    public static DataSource credentials(String method) {
        return new PoolProbe.CredentialDataSource(method);
    }

    public static String jdbcUrl() {
        return PoolProbe.BASE_URL;
    }

    public static Credentials currentLogin() throws IOException {
        var login = PoolProbe.currentCredentials("login");
        return Credentials.of(login.getProperty("user"), login.getProperty("password"));
    }

    public static int pid(Connection connection) throws SQLException {
        return PoolProbe.backendPid(connection);
    }
}
