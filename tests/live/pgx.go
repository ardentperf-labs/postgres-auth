package main

import (
	"bufio"
	"context"
	"fmt"
	"os"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func main() {
	ctx := context.Background()
	dsn := "host=127.0.0.1 port=" + os.Getenv("TEST_PORT") +
		" dbname=postgres user=app sslmode=verify-full sslrootcert=root.crt passfile=pgpass"
	cfg, err := pgxpool.ParseConfig(dsn)
	check(err)
	cfg.MaxConns = 2
	cfg.BeforeConnect = func(ctx context.Context, c *pgx.ConnConfig) error {
		next, err := pgx.ParseConfig(dsn)
		if err != nil {
			return err
		}
		*c = *next
		return nil
	}
	pool, err := pgxpool.NewWithConfig(ctx, cfg)
	check(err)
	defer pool.Close()
	signal := bufio.NewScanner(os.Stdin)
	for i := 0; i < 2; i++ {
		conn, err := pool.Acquire(ctx)
		check(err)
		defer conn.Release()
		fmt.Println(conn.Conn().PgConn().PID())
		signal.Scan()
	}
}
