<?php
while (fgets(STDIN) !== false) {
    $dsn = file_get_contents("input");
    $conn = getenv("DIRECT_CONTROL") ? pg_connect($dsn) : @pg_pconnect($dsn);
    if (!$conn) {
        $error = error_get_last()['message'];
        if (str_contains($error, "certificate verify failed")) echo "untrusted\n";
        elseif (str_contains($error, "password authentication failed")) echo "rejected\n";
        else echo "failed\n";
    } else {
        $pid = pg_get_pid($conn);
        pg_close($conn);
        echo $pid, PHP_EOL;
    }
}
