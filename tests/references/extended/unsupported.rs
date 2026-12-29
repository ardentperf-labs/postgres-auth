use tokio_postgres::Config;
fn main() {
    for dsn in [false, true] {
        for key in [
            "application_name",
            "passfile",
            "sslrootcert",
            "sslcert",
            "sslkey",
            "service",
            "servicefile",
        ] {
            let value = if dsn {
                format!("host=127.0.0.1 dbname=postgres user=app {}=fixture", key)
            } else {
                format!("postgresql://app@127.0.0.1/postgres?{}=fixture", key)
            };
            let parsed = value.parse::<Config>();
            if key == "application_name" {
                assert!(parsed.is_ok());
                continue;
            }
            println!(
                "tokio-postgres {} {}: {:?}",
                if dsn { "DSN" } else { "URI" },
                key,
                parsed.unwrap_err()
            );
        }
    }
}
