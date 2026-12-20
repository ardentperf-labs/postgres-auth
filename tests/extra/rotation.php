<?php
final class Pool {
    private array $idle = [];
    public function borrow(): PgSql\Connection {
        return array_pop($this->idle) ??
            pg_connect(getenv('DATABASE_URL'), PGSQL_CONNECT_FORCE_NEW);
    }
    public function release(PgSql\Connection $client): void {
        $this->idle[] = $client;
    }
}
$pool = new Pool();
$held = [];
for ($i=0; $i<2; $i++) {
    $client = getenv('DIRECT') === 'yes'
        ? pg_connect(getenv('DATABASE_URL'), PGSQL_CONNECT_FORCE_NEW)
        : $pool->borrow();
    $held[] = $client;
    echo pg_get_pid($client), PHP_EOL;
    fgets(STDIN);
}
foreach ($held as $client) {
    if (getenv('DIRECT') === 'yes') pg_close($client);
    else $pool->release($client);
}
