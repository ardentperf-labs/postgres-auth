<?php
$held = [];
for ($i=0; $i<2; $i++) {
    $client = pg_connect(getenv('DATABASE_URL'), PGSQL_CONNECT_FORCE_NEW);
    $held[] = $client;
    echo pg_get_pid($client), PHP_EOL;
    fgets(STDIN);
}
foreach ($held as $client) pg_close($client);
