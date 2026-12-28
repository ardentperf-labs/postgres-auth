use anyhow::{Context, Result};
use bb8_postgres::{PostgresConnectionManager, bb8};
use diesel::r2d2::{ConnectionManager, ManageConnection};
use diesel::{Connection, PgConnection, RunQueryDsl};
use mobc_postgres::{PgConnectionManager, mobc};
use native_tls::{Certificate, Identity, TlsConnector};
use postgres_native_tls::MakeTlsConnector;
use sqlx::postgres::{PgConnectOptions, PgPoolOptions, PgSslMode};
use std::sync::{Arc, Mutex};
use std::{env, fs, io, pin::Pin, time::Duration};
use tokio::sync::Notify;
use tokio::task::JoinHandle;
use tokio_postgres::{Client, Config, Socket, config::SslMode, tls::MakeTlsConnect};

const PID: &str = "select pg_backend_pid() as pid";
const TIMEOUT: Duration = Duration::from_secs(30);

#[derive(Clone, Copy)]
struct Provider {
    port: u16,
    cert: bool,
    trust: bool,
}

impl Provider {
    fn login(self) -> Result<(String, Option<String>)> {
        if self.cert {
            return Ok(("reader".to_owned(), None));
        }
        let login = fs::read_to_string("login").context("read fixture login")?;
        let (user, password) = login
            .trim_end_matches('\n')
            .split_once('\n')
            .context("login format")?;
        Ok((user.to_owned(), Some(password.to_owned())))
    }

    fn identity(self) -> Result<Option<(String, String)>> {
        if !self.cert {
            return Ok(None);
        }
        if self.trust {
            return Ok(Some(("a.crt".to_owned(), "a.key".to_owned())));
        }
        let stage = fs::read_to_string("stage")?;
        let stage = stage.trim();
        Ok(Some((format!("{stage}.crt"), format!("{stage}.key"))))
    }

    fn tokio_config(self) -> Config {
        let mut config = Config::new();
        config
            .host("127.0.0.1")
            .port(self.port)
            .dbname("postgres")
            .ssl_mode(SslMode::Require)
            .connect_timeout(TIMEOUT);
        config
    }

    fn tokio_options(self, mut config: Config) -> Result<(Config, MakeTlsConnector)> {
        let (user, password) = self.login()?;
        config.user(user);
        if let Some(password) = password {
            config.password(password);
        }
        let mut tls = TlsConnector::builder();
        tls.add_root_certificate(Certificate::from_pem(&fs::read("root.crt")?)?);
        if let Some((cert, key)) = self.identity()? {
            tls.identity(Identity::from_pkcs8(&fs::read(cert)?, &fs::read(key)?)?);
        }
        Ok((config, MakeTlsConnector::new(tls.build()?)))
    }

    fn diesel_options(self) -> Result<String> {
        fn escape(value: &str) -> String {
            value.replace('\\', "\\\\").replace('\'', "\\'")
        }

        let (user, password) = self.login()?;
        let user = escape(&user);
        let mut dsn = format!(
            "host=127.0.0.1 port={} dbname=postgres sslmode=verify-full sslrootcert=root.crt user='{user}'",
            self.port
        );
        if let Some(password) = password {
            dsn.push_str(&format!(" password='{}'", escape(&password)));
        }
        if let Some((cert, key)) = self.identity()? {
            dsn.push_str(&format!(" sslcert={cert} sslkey={key}"));
        }
        Ok(dsn)
    }

    fn sqlx_options(self) -> Result<PgConnectOptions> {
        let (user, password) = self.login()?;
        let mut options = PgConnectOptions::new()
            .host("127.0.0.1")
            .port(self.port)
            .database("postgres")
            .username(&user)
            .ssl_mode(PgSslMode::VerifyFull)
            .ssl_root_cert("root.crt");
        if let Some(password) = password {
            options = options.password(&password);
        }
        if let Some((cert, key)) = self.identity()? {
            options = options
                .ssl_client_cert_from_pem(fs::read(cert)?)
                .ssl_client_key_from_pem(fs::read(key)?);
        }
        Ok(options)
    }

    async fn connect(self) -> Result<Client> {
        let (config, tls) = self.tokio_options(self.tokio_config())?;
        let (client, connection) = config.connect(tls).await?;
        tokio::spawn(connection);
        Ok(client)
    }
}

// Leave login and connection management with the stock manager. Rebuild
// only the TLS inputs when tokio-postgres prepares a new connection.
#[derive(Clone)]
struct ReloadTls;

impl MakeTlsConnect<Socket> for ReloadTls {
    type Stream = <MakeTlsConnector as MakeTlsConnect<Socket>>::Stream;
    type TlsConnect = postgres_native_tls::TlsConnector;
    type Error = Box<dyn std::error::Error + Send + Sync>;

    fn make_tls_connect(&mut self, domain: &str) -> Result<Self::TlsConnect, Self::Error> {
        let tls = TlsConnector::builder()
            .add_root_certificate(Certificate::from_pem(&fs::read("root.crt")?)?)
            .identity(Identity::from_pkcs8(
                &fs::read("client.crt")?,
                &fs::read("client.key")?,
            )?)
            .build()?;
        Ok(postgres_native_tls::TlsConnector::new(tls, domain))
    }
}

struct ReloadBb8(Provider);

impl bb8::ManageConnection for ReloadBb8 {
    type Connection = Client;
    type Error = io::Error;

    async fn connect(&self) -> io::Result<Client> {
        self.0.connect().await.map_err(io::Error::other)
    }

    async fn is_valid(&self, client: &mut Client) -> io::Result<()> {
        client.simple_query("").await.map_err(io::Error::other)?;
        Ok(())
    }

    fn has_broken(&self, client: &mut Client) -> bool {
        client.is_closed()
    }
}

struct ReloadMobc(Provider);

#[async_trait::async_trait]
impl mobc::Manager for ReloadMobc {
    type Connection = Client;
    type Error = io::Error;

    async fn connect(&self) -> io::Result<Client> {
        self.0.connect().await.map_err(io::Error::other)
    }

    async fn check(&self, client: Client) -> io::Result<Client> {
        client.simple_query("").await.map_err(io::Error::other)?;
        Ok(client)
    }
}

struct ReloadDeadpool(Provider);

impl deadpool_postgres::Connect for ReloadDeadpool {
    fn connect(
        &self,
        template: &Config,
    ) -> Pin<
        Box<
            dyn Future<Output = Result<(Client, JoinHandle<()>), tokio_postgres::Error>>
                + Send
                + '_,
        >,
    > {
        let template = template.clone();
        Box::pin(async move {
            // Connect's error type is tokio_postgres::Error. A bad fixture should fail this test.
            let (config, tls) = self
                .0
                .tokio_options(template)
                .expect("load fixture credentials");
            let (client, connection) = config.connect(tls).await?;
            let task = tokio::spawn(async move {
                if let Err(error) = connection.await {
                    eprintln!("PostgreSQL connection failed: {error}");
                }
            });
            Ok((client, task))
        })
    }
}

struct ReloadDiesel {
    provider: Provider,
    health: ConnectionManager<PgConnection>,
}

impl ManageConnection for ReloadDiesel {
    type Connection = PgConnection;
    type Error = io::Error;

    fn connect(&self) -> io::Result<PgConnection> {
        let dsn = self.provider.diesel_options().map_err(io::Error::other)?;
        PgConnection::establish(&dsn).map_err(io::Error::other)
    }

    fn is_valid(&self, connection: &mut PgConnection) -> io::Result<()> {
        self.health.is_valid(connection).map_err(io::Error::other)
    }

    fn has_broken(&self, connection: &mut PgConnection) -> bool {
        self.health.has_broken(connection)
    }
}

#[derive(diesel::QueryableByName)]
struct Backend {
    #[diesel(sql_type = diesel::sql_types::Integer)]
    pid: i32,
}

fn report(pid: i32) -> Result<bool> {
    println!("{pid}");
    Ok(io::stdin().read_line(&mut String::new())? != 0)
}

async fn report_tokio(client: &Client) -> Result<bool> {
    report(client.query_one(PID, &[]).await?.get(0))
}

fn rejected(error: &(dyn std::error::Error + 'static)) -> Result<()> {
    let mut cause = Some(error);
    while let Some(error) = cause {
        if error
            .downcast_ref::<native_tls::Error>()
            .is_some_and(|failure| failure.to_string().contains("certificate verify failed"))
        {
            println!("untrusted");
            io::stdin().read_line(&mut String::new())?;
            return Ok(());
        }
        if error
            .downcast_ref::<tokio_postgres::Error>()
            .and_then(tokio_postgres::Error::code)
            .is_some_and(|code| *code == tokio_postgres::error::SqlState::INVALID_PASSWORD)
            || error
                .downcast_ref::<sqlx::Error>()
                .and_then(sqlx::Error::as_database_error)
                .is_some_and(|error| error.code().as_deref() == Some("28P01"))
        {
            println!("rejected");
            io::stdin().read_line(&mut String::new())?;
            return Ok(());
        }
        cause = error.source();
    }
    anyhow::bail!("unexpected pool connection error: {error:?}");
}

#[derive(Debug)]
struct Bb8Errors<E> {
    error: Arc<Mutex<Option<E>>>,
    available: Arc<Notify>,
}

impl<E: std::error::Error + Send + 'static> bb8::ErrorSink<E> for Bb8Errors<E> {
    fn sink(&self, error: E) {
        *self.error.lock().expect("bb8 error sink") = Some(error);
        self.available.notify_one();
    }

    fn boxed_clone(&self) -> Box<dyn bb8::ErrorSink<E>> {
        Box::new(Self {
            error: Arc::clone(&self.error),
            available: Arc::clone(&self.available),
        })
    }
}

async fn test_bb8<M>(manager: M) -> Result<()>
where
    M: bb8::ManageConnection<Connection = Client>,
    M::Error: std::error::Error + Send + Sync + 'static,
{
    // bb8's asynchronous connection creation reports authentication failures to the sink.
    let error = Arc::new(Mutex::new(None));
    let available = Arc::new(Notify::new());
    let pool = bb8::Pool::builder()
        .error_sink(Box::new(Bb8Errors {
            error: Arc::clone(&error),
            available: Arc::clone(&available),
        }))
        .max_size(2)
        .connection_timeout(TIMEOUT)
        .retry_connection(false)
        .build(manager)
        .await?;
    let first = pool.get().await?;
    if report_tokio(&first).await? {
        tokio::select! {
            second = pool.get() => {
                let second = second?;
                report_tokio(&second).await?;
            }
            _ = available.notified() => {
                let failure = error.lock().expect("bb8 error sink").take()
                    .context("bb8 reported no connection error")?;
                rejected(&failure)?;
            }
        }
    }
    Ok(())
}

async fn test_mobc<M>(manager: M) -> Result<()>
where
    M: mobc::Manager<Connection = Client>,
    M::Error: std::error::Error + Send + Sync + 'static,
{
    let pool = mobc::Pool::builder()
        .max_open(2)
        .get_timeout(Some(TIMEOUT))
        .build(manager);
    let first = pool.get().await?;
    if report_tokio(&first).await? {
        match pool.get().await {
            Ok(second) => {
                report_tokio(&second).await?;
            }
            Err(mobc::Error::Inner(error)) => rejected(&error)?,
            Err(error) => return Err(error.into()),
        }
    }
    Ok(())
}

async fn test_deadpool(provider: Provider) -> Result<()> {
    let manager = deadpool_postgres::Manager::from_connect(
        provider.tokio_config(),
        ReloadDeadpool(provider),
        Default::default(),
    );
    let pool = deadpool_postgres::Pool::builder(manager)
        .max_size(2)
        .build()?;
    let first = pool.get().await?;
    if report_tokio(&first).await? {
        let second = pool.get().await?;
        report_tokio(&second).await?;
    }
    Ok(())
}

fn test_diesel(provider: Provider) -> Result<()> {
    let manager = ReloadDiesel {
        provider,
        health: ConnectionManager::new(""),
    };
    let pool = diesel::r2d2::Pool::builder()
        .min_idle(Some(0))
        .max_size(2)
        .connection_timeout(TIMEOUT)
        .build(manager)?;
    let mut first = pool.get()?;
    if report(
        diesel::sql_query(PID)
            .get_result::<Backend>(&mut first)?
            .pid,
    )? {
        let mut second = pool.get()?;
        report(
            diesel::sql_query(PID)
                .get_result::<Backend>(&mut second)?
                .pid,
        )?;
    }
    Ok(())
}

async fn test_sqlx(provider: Provider) -> Result<()> {
    let options = PgPoolOptions::new()
        .max_connections(2)
        .acquire_timeout(TIMEOUT);
    let pool = options.connect_with(provider.sqlx_options()?).await?;
    let mut first = pool.acquire().await?;
    if report(sqlx::query_scalar(PID).fetch_one(&mut *first).await?)? {
        pool.set_connect_options(provider.sqlx_options()?);
        match pool.acquire().await {
            Ok(mut second) => {
                report(sqlx::query_scalar(PID).fetch_one(&mut *second).await?)?;
            }
            Err(error) => rejected(&error)?,
        }
    }
    Ok(())
}

#[tokio::main(worker_threads = 2)]
async fn main() -> Result<()> {
    let mut args = env::args().skip(1);
    let group = args.next().context("pool name")?;
    let mode = args.next().context("pool setup")?;
    let method = args.next().context("field")?;
    let provider = Provider {
        port: env::var("PORT")?.parse()?,
        cert: matches!(method.as_str(), "cert" | "trust"),
        trust: method == "trust",
    };
    match (group.as_str(), mode.as_str()) {
        ("bb8", "fixed") => {
            let (config, tls) = provider.tokio_options(provider.tokio_config())?;
            test_bb8(PostgresConnectionManager::new(config, tls)).await
        }
        ("mobc", "fixed") => {
            let (config, tls) = provider.tokio_options(provider.tokio_config())?;
            test_mobc(PgConnectionManager::new(config, tls)).await
        }
        ("bb8" | "mobc", "tls") if provider.cert => {
            let mut config = provider.tokio_config();
            config.user("reader");
            if group == "bb8" {
                test_bb8(PostgresConnectionManager::new(config, ReloadTls)).await
            } else {
                test_mobc(PgConnectionManager::new(config, ReloadTls)).await
            }
        }
        ("bb8", "app") => test_bb8(ReloadBb8(provider)).await,
        ("mobc", "app") => test_mobc(ReloadMobc(provider)).await,
        ("dead", "app") => test_deadpool(provider).await,
        ("diesel", "app") => test_diesel(provider),
        ("sqlx", "app") => test_sqlx(provider).await,
        _ => anyhow::bail!("unknown setup {group} {mode}"),
    }
}
