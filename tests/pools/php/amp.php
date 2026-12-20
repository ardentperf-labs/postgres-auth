<?php
require __DIR__ . '/vendor/autoload.php';
use Amp\Postgres\{PostgresConfig, PostgresConnectionPool};
use function Amp\Postgres\postgresConnector;

$config = new PostgresConfig("127.0.0.1", (int)getenv("PGPORT"),
    database: "postgres", sslMode: "verify-full");
$source = getenv("DIRECT") === "yes" ? null : new PostgresConnectionPool($config, 2);
$held = [];
for ($i = 0; $i < 2; ++$i) {
    $db = $source ?? postgresConnector()->connect($config);
    // Transactions pin distinct physical connections in the pool.
    $tx = $db->beginTransaction();
    $held[] = $tx;
    echo $tx->query("select pg_backend_pid() as pid")->fetchRow()["pid"], PHP_EOL;
    fgets(STDIN);
}
foreach ($held as $tx) $tx->rollback();
$source?->close();
