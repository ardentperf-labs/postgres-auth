use deadpool_postgres::Config;
fn main() {
    for style in ["DSN", "URI"] {
        for key in ["application_name", "passfile", "service", "servicefile", "sslcert", "sslkey", "sslrootcert", "sslcapath"] {
            let url = if style == "DSN" {
                format!("host=127.0.0.1 dbname=postgres user=app {key}=fixture")
            } else {
                format!("postgresql://app@127.0.0.1/postgres?{key}=fixture")
            };
            let mut cfg = Config::new();
            cfg.url = Some(url);
            let result = cfg.get_pg_config();
            if key == "application_name" {
                assert_eq!(result.unwrap().get_application_name(), Some("fixture"));
            } else {
                let error = format!("{:?}", result.unwrap_err());
                assert!(error.contains("UnknownOption") && error.contains(key), "{error}");
                println!("deadpool_postgres Config.url {style} {key} => UnknownOption");
            }
        }
    }
}
