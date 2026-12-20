use deadpool_postgres::{Manager, Pool};
#[cfg(feature = "libpq")]
use diesel::{PgConnection, RunQueryDsl, r2d2::ConnectionManager};
use native_tls::{Certificate, Identity, TlsConnector};
use postgres_native_tls::MakeTlsConnector;
use sqlx::postgres::{PgConnectOptions, PgPoolOptions, PgSslMode};
use std::{fs, io};
use tokio_postgres::{Socket, tls::MakeTlsConnect};

type Error = Box<dyn std::error::Error + Send + Sync>;
const PID: &str = "select pg_backend_pid() as pid";

fn report(pid: i32) {
    println!("{pid}");
    io::stdin().read_line(&mut String::new()).unwrap();
}

// snippet dead-tls
fn tls() -> Result<MakeTlsConnector, Error> {
    let pair = Identity::from_pkcs8(&fs::read("client.crt")?, &fs::read("client.key")?)?;
    let connector = TlsConnector::builder()
        .identity(pair)
        .add_root_certificate(Certificate::from_pem(&fs::read("root.crt")?)?)
        .build()?;
    Ok(MakeTlsConnector::new(connector))
}
// end

// snippet dead-fresh
#[derive(Clone)]
struct Reload;

impl MakeTlsConnect<Socket> for Reload {
    type Stream = <MakeTlsConnector as MakeTlsConnect<Socket>>::Stream;
    type TlsConnect = postgres_native_tls::TlsConnector;
    type Error = Error;

    fn make_tls_connect(&mut self, domain: &str) -> Result<Self::TlsConnect, Error> {
        MakeTlsConnect::<Socket>::make_tls_connect(&mut tls()?, domain).map_err(Into::into)
    }
}
// end

#[cfg(feature = "libpq")]
#[derive(diesel::QueryableByName)]
struct Backend {
    #[diesel(sql_type = diesel::sql_types::Integer)]
    pid: i32,
}

#[tokio::main(worker_threads = 2)]
async fn main() -> Result<(), Error> {
    let mode = std::env::args().nth(1).unwrap();
    let port: u16 = std::env::args().nth(2).unwrap().parse()?;
    // snippet rust-path
    let dsn = format!(
        "postgresql://reader@127.0.0.1:{port}/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key"
    );
    // end
    let direct = std::env::var("DIRECT")? == "yes";
    if mode.starts_with("sqlx") {
        if direct {
            use sqlx::{Connection, PgConnection};
            let opts = if mode == "sqlx-fixed" {
                Some(
                    PgConnectOptions::new()
                        .host("127.0.0.1")
                        .port(port)
                        .username("reader")
                        .database("postgres")
                        .ssl_mode(PgSslMode::VerifyFull)
                        .ssl_root_cert("root.crt")
                        .ssl_client_cert_from_pem(fs::read("client.crt")?)
                        .ssl_client_key_from_pem(fs::read("client.key")?),
                )
            } else {
                None
            };
            let url = if mode == "sqlx-pass" {
                format!(
                    "postgresql://app@127.0.0.1:{port}/postgres?sslmode=verify-full&sslrootcert=root.crt"
                )
            } else {
                dsn
            };
            let mut held = vec![];
            for _ in 0..2 {
                let mut c = if let Some(ref config) = opts {
                    PgConnection::connect_with(config).await?
                } else {
                    PgConnection::connect(&url).await?
                };
                report(sqlx::query_scalar(PID).fetch_one(&mut c).await?);
                held.push(c);
            }
            return Ok(());
        }
        let pool = if mode == "sqlx-fixed" {
            // snippet sqlx-fixed
            let options = PgConnectOptions::new()
                .host("127.0.0.1")
                .port(port)
                .username("reader")
                .database("postgres")
                .ssl_mode(PgSslMode::VerifyFull)
                .ssl_root_cert("root.crt")
                .ssl_client_cert_from_pem(fs::read("client.crt")?)
                .ssl_client_key_from_pem(fs::read("client.key")?);
            PgPoolOptions::new().connect_with(options).await?
            // end
        } else if mode == "sqlx-pass" {
            // snippet sqlx-pass
            let url = format!(
                "postgresql://app@127.0.0.1:{port}/postgres?sslmode=verify-full&sslrootcert=root.crt"
            );
            // end
            PgPoolOptions::new().connect(&url).await?
        } else {
            PgPoolOptions::new().connect(&dsn).await?
        };
        let mut held = vec![];
        for _ in 0..2 {
            let mut c = match pool.acquire().await {
                Err(sqlx::Error::Database(e)) if e.code().as_deref() == Some("28P01") => {
                    println!("rejected");
                    io::stdin().read_line(&mut String::new())?;
                    break;
                }
                result => result?,
            };
            report(sqlx::query_scalar(PID).fetch_one(&mut *c).await?);
            held.push(c);
        }
    } else if mode.starts_with("diesel") {
        #[cfg(not(feature = "libpq"))]
        panic!("build with --features libpq");
        #[cfg(feature = "libpq")]
        {
            let url = if mode.starts_with("diesel-pass") {
                // snippet diesel-pass
                format!(
                    "postgresql://app@127.0.0.1:{port}/postgres?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass"
                )
                // end
            } else {
                dsn
            };
            if direct {
                use diesel::Connection;
                let mut held = vec![];
                for _ in 0..2 {
                    let mut c = PgConnection::establish(&url)?;
                    report(diesel::sql_query(PID).get_result::<Backend>(&mut c)?.pid);
                    held.push(c);
                }
                return Ok(());
            }
            let manager = ConnectionManager::<PgConnection>::new(url);
            let pool = diesel::r2d2::Pool::builder()
                .min_idle(Some(0))
                .max_size(2)
                .build(manager)?;
            let mut held = vec![];
            for _ in 0..2 {
                let mut c = pool.get()?;
                report(diesel::sql_query(PID).get_result::<Backend>(&mut c)?.pid);
                held.push(c);
            }
        }
    } else {
        let mut cfg = tokio_postgres::Config::new();
        cfg.host("127.0.0.1")
            .port(port)
            .user("reader")
            .dbname("postgres")
            .ssl_mode(tokio_postgres::config::SslMode::Require);
        if direct {
            let fixed = tls()?;
            let mut held = vec![];
            for _ in 0..2 {
                let c = if mode == "dead-fresh" {
                    let (client, connection) = cfg.connect(Reload).await?;
                    tokio::spawn(connection);
                    client
                } else {
                    let (client, connection) = cfg.connect(fixed.clone()).await?;
                    tokio::spawn(connection);
                    client
                };
                report(c.query_one(PID, &[]).await?.get(0));
                held.push(c);
            }
            return Ok(());
        }
        let manager = if mode == "dead-fresh" {
            // snippet dead-manager
            Manager::new(cfg, Reload)
            // end
        } else {
            // snippet dead-fixed
            Manager::new(cfg, tls()?)
            // end
        };
        let pool = Pool::builder(manager).max_size(2).build()?;
        let mut held = vec![];
        for _ in 0..2 {
            let c = pool.get().await?;
            report(c.query_one(PID, &[]).await?.get(0));
            held.push(c);
        }
    }
    Ok(())
}
