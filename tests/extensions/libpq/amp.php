<?php declare(strict_types=1);

require __DIR__ . '/../../pools/php/vendor/autoload.php';

use Amp\Cancellation;
use Amp\Postgres\{PgSqlConnection, PostgresConfig, PostgresConnection, PostgresConnectionPool};
use Amp\Sql\{SqlConfig, SqlConnector};

final class CredentialConnector implements SqlConnector
{
    public function __construct(private readonly string $method) {}

    public function connect(SqlConfig $config, ?Cancellation $cancellation = null): PostgresConnection
    {
        if (!$config instanceof PostgresConfig) {
            throw new TypeError('PostgresConfig required');
        }
        if ($this->method !== 'cert') {
            [$user, $password] = file('login', FILE_IGNORE_NEW_LINES);
            return PgSqlConnection::connect($config->withUser($user)->withPassword($password), $cancellation);
        }

        // PostgresConfig cannot carry these libpq settings. Limit the update to
        // this serialized probe's connect call.
        $stage = trim(file_get_contents('stage'));
        $previousCert = getenv('PGSSLCERT');
        $previousKey = getenv('PGSSLKEY');
        try {
            putenv("PGSSLCERT=$stage.crt");
            putenv("PGSSLKEY=$stage.key");
            return PgSqlConnection::connect($config->withUser('reader'), $cancellation);
        } finally {
            putenv($previousCert === false ? 'PGSSLCERT' : "PGSSLCERT=$previousCert");
            putenv($previousKey === false ? 'PGSSLKEY' : "PGSSLKEY=$previousKey");
        }
    }
}

$config = new PostgresConfig('127.0.0.1', (int) getenv('PORT'), database: 'postgres', sslMode: 'verify-full');
$pool = new PostgresConnectionPool($config, 2, connector: new CredentialConnector($argv[1]));
$held = [];
for ($i = 0; $i < 2; ++$i) {
    $transaction = $pool->beginTransaction();
    $held[] = $transaction;
    echo $transaction->query('SELECT pg_backend_pid() AS pid')->fetchRow()['pid'], PHP_EOL;
    if (fgets(STDIN) === false) {
        break;
    }
}
foreach (array_reverse($held) as $transaction) {
    $transaction->rollback();
}
$pool->close();
