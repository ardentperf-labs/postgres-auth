<?php
require './tests/pools/php/vendor/autoload.php';
use Amp\Postgres\PostgresConfig;
foreach (['semicolon' => ';', 'space' => ' '] as $form => $delimiter) {
    $base = implode($delimiter, ['hostname=localhost:65123', 'database=postgres', 'username=app', 'sslMode=verify-full']);
    $expected = PostgresConfig::fromString($base)->getConnectionString();
    if (!str_contains($expected, 'port=65123') || !str_contains($expected, 'sslmode=verify-full')) {
        throw new Exception("control failed");
    }
    foreach (['passfile', 'service', 'servicefile', 'sslcert', 'sslkey', 'sslrootcert', 'sslcapath'] as $key) {
        $parsed = PostgresConfig::fromString($base . $delimiter . $key . '=fixture');
        if ($parsed->getConnectionString() !== $expected) throw new Exception("unexpected field $key");
        echo "Amp $form $key => omitted\n";
    }
}
try {
    PostgresConfig::fromString('postgresql://app@127.0.0.1/postgres?sslrootcert=fixture');
    throw new Exception("unexpected URI success");
} catch (ValueError $err) {
    echo "Amp URI => ", $err->getMessage(), "\n";
}
