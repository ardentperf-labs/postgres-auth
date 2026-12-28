package main

import (
	"bufio"
	"context"
	"database/sql"
	"database/sql/driver"
	"fmt"
	"os"
	"strings"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/jackc/pgx/v5/stdlib"
	"github.com/lib/pq"
)

func check(err error) {
	if err != nil {
		panic(err)
	}
}
func read(path string) string {
	v, err := os.ReadFile(path)
	check(err)
	return strings.TrimSuffix(string(v), "\n")
}
func settings() string {
	dsn := "host=127.0.0.1 port=" + os.Getenv("PORT") + " dbname=postgres sslmode=verify-full sslrootcert=root.crt"
	if os.Args[2] == "cert" {
		name := read("stage")
		return dsn + " user=reader sslcert=" + name + ".crt sslkey=" + name + ".key"
	}
	user, pass, _ := strings.Cut(read("login"), "\n")
	quote := strings.NewReplacer(`\`, `\\`, "'", `\'`)
	return dsn + " user='" + quote.Replace(user) + "' password='" + quote.Replace(pass) + "'"
}

type connector struct{}

func (connector) Driver() driver.Driver { return &pq.Driver{} }
func (connector) Connect(ctx context.Context) (driver.Conn, error) {
	next, err := pq.NewConnector(settings())
	if err != nil {
		return nil, err
	}
	return next.Connect(ctx)
}
func refresh(_ context.Context, c *pgx.ConnConfig) error {
	next, err := pgx.ParseConfig(settings())
	if err != nil {
		return err
	}
	trace, err := os.OpenFile("callbacks", os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0600)
	check(err)
	_, err = fmt.Fprintln(trace, read("stage"))
	check(err)
	check(trace.Close())
	*c = *next
	return nil
}
func main() {
	ctx := context.Background()
	var db *sql.DB
	var pool *pgxpool.Pool
	switch os.Args[1] {
	case "pq":
		db = sql.OpenDB(connector{})
	case "pgxsql":
		cfg, err := pgx.ParseConfig(settings())
		check(err)
		db = stdlib.OpenDB(*cfg, stdlib.OptionBeforeConnect(refresh))
	case "pgx":
		cfg, err := pgxpool.ParseConfig(settings())
		check(err)
		cfg.BeforeConnect = refresh
		pool, err = pgxpool.NewWithConfig(ctx, cfg)
		check(err)
		defer pool.Close()
	}
	if db != nil {
		defer db.Close()
	}
	signal := bufio.NewScanner(os.Stdin)
	for range 2 {
		var pid int
		if db != nil {
			c, err := db.Conn(ctx)
			check(err)
			defer c.Close()
			check(c.QueryRowContext(ctx, "select pg_backend_pid()").Scan(&pid))
		} else {
			c, err := pool.Acquire(ctx)
			check(err)
			defer c.Release()
			pid = int(c.Conn().PgConn().PID())
		}
		fmt.Println(pid)
		signal.Scan()
	}
}
