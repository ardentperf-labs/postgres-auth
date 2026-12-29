<?php
require './tests/pools/php/vendor/autoload.php';
use Amp\Postgres\PostgresConfig;
$basic="host=127.0.0.1 port=5432 dbname=postgres user=reader sslmode=verify-full";
$cfg=PostgresConfig::fromString($basic)->getConnectionString();
if (!str_contains($cfg,'sslmode=verify-full')) throw new Exception("control");
foreach (['passfile','sslcert','sslkey','sslrootcert','service','servicefile'] as $field) {
  $value=PostgresConfig::fromString("$basic $field=fixture")->getConnectionString();
  if ($value!==$cfg) throw new Exception("configuration changed: $field");
  echo "PostgresConfig::fromString $field omitted by getConnectionString()\n";
}
