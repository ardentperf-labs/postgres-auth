use sqlx::{Connection, PgConnection, postgres::{PgConnectOptions, PgPoolOptions}};
use std::{env, io};
type Error = Box<dyn std::error::Error + Send + Sync>;

fn report(pid: i32) {
    println!("{pid}");
    io::stdin().read_line(&mut String::new()).unwrap();
}

#[tokio::main(worker_threads = 2)]
async fn main() -> Result<(), Error> {
    let direct = env::var("DIRECT")? == "yes";
    let cached = env::var("ROUTE")? == "cached";
    let opts = PgConnectOptions::new();
    let mut held = vec![];
    if direct {
        for _ in 0..2 {
            let current = if cached { opts.clone() } else { PgConnectOptions::new() };
            let mut c = match PgConnection::connect_with(&current).await {
                Err(sqlx::Error::Database(e)) if e.code().as_deref() == Some("28P01") => {
                    println!("rejected");
                    io::stdin().read_line(&mut String::new())?;
                    break;
                }
                result => result?,
            };
            report(sqlx::query_scalar("select pg_backend_pid()").fetch_one(&mut c).await?);
            held.push(c);
        }
    } else {
        let pool = PgPoolOptions::new().max_connections(2).connect_with(opts).await?;
        let mut leased = vec![];
        for _ in 0..2 {
            let mut c = match pool.acquire().await {
                Err(sqlx::Error::Database(e)) if e.code().as_deref() == Some("28P01") => {
                    println!("rejected");
                    io::stdin().read_line(&mut String::new())?;
                    break;
                }
                result => result?,
            };
            report(sqlx::query_scalar("select pg_backend_pid()").fetch_one(&mut *c).await?);
            leased.push(c);
        }
    }
    Ok(())
}
