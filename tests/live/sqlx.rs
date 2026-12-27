use sqlx::{Connection, PgConnection, postgres::PgPoolOptions};
use std::{env, fs, io};

fn url() -> io::Result<String> {
    fs::read_to_string("url")
}

async fn report(conn: &mut PgConnection) -> Result<(), Box<dyn std::error::Error>> {
    let pid: i32 = sqlx::query_scalar("select pg_backend_pid()")
        .fetch_one(conn)
        .await?;
    println!("{pid}");
    io::stdin().read_line(&mut String::new())?;
    Ok(())
}

#[tokio::main(worker_threads = 2)]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    if env::var("DIRECT")? == "yes" {
        let mut first = PgConnection::connect(&url()?).await?;
        report(&mut first).await?;
        report(&mut PgConnection::connect(&url()?).await?).await?;
    } else {
        let pool = PgPoolOptions::new()
            .max_connections(2)
            .connect(&url()?)
            .await?;
        let mut first = pool.acquire().await?;
        report(&mut first).await?;
        pool.set_connect_options(url()?.parse()?);
        let mut second = pool.acquire().await?;
        report(&mut second).await?;
    }
    Ok(())
}
