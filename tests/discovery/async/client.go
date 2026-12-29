package main

import (
	"bufio"
	"context"
	"database/sql"
	"database/sql/driver"
	"fmt"
	"net"
	"os"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/jackc/pgx/v5/stdlib"
	"github.com/lib/pq"
)

type dialer struct{}

func (dialer) Dial(n, a string) (net.Conn, error) { return net.Dial(n, a) }
func (dialer) DialTimeout(n, a string, t time.Duration) (net.Conn, error) {
	return net.DialTimeout(n, a, t)
}

func must[T any](v T, e error) T {
	if e != nil {
		panic(e)
	}
	return v
}

func check(e error) {
	if e != nil {
		panic(e)
	}
}

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	mode, dsn := os.Args[1], os.Getenv("FIXED_DSN")
	var db *sql.DB
	var pool *pgxpool.Pool
	var connector driver.Connector
	var cfg *pgx.ConnConfig
	var wire *pgconn.Config
	switch mode {
	case "pq-sql":
		db = must(sql.Open("postgres", dsn))
	case "pq-connector", "pq-opendb":
		connector = must(pq.NewConnector(dsn))
		if mode == "pq-opendb" {
			db = sql.OpenDB(connector)
		}
	case "pq-config", "pq-configdb":
		connector = must(pq.NewConnectorConfig(must(pq.NewConfig(dsn))))
		if mode == "pq-configdb" {
			db = sql.OpenDB(connector)
		}
	case "wire-config":
		wire = must(pgconn.ParseConfig(dsn))
	case "pgx-config":
		cfg = must(pgx.ParseConfig(dsn))
	case "pgx-pool":
		pool = must(pgxpool.New(ctx, dsn))
	case "pgx-pool-config":
		pool = must(pgxpool.NewWithConfig(ctx, must(pgxpool.ParseConfig(dsn))))
	case "pgx-sql":
		db = must(sql.Open("pgx", dsn))
	case "pgx-sql-version":
		db = must(sql.Open("pgx/v5", dsn))
	case "pgx-opendb":
		db = stdlib.OpenDB(*must(pgx.ParseConfig(dsn)))
	case "pgx-get":
		db = sql.OpenDB(stdlib.GetConnector(*must(pgx.ParseConfig(dsn))))
	case "pgx-openconnector":
		db = sql.OpenDB(must(stdlib.GetDefaultDriver().(driver.DriverContext).OpenConnector(dsn)))
	case "pgx-register":
		name := stdlib.RegisterConnConfig(must(pgx.ParseConfig(dsn)))
		defer stdlib.UnregisterConnConfig(name)
		db = must(sql.Open("pgx", name))
	case "pgx-from-pool", "pgx-get-pool":
		pool = must(pgxpool.New(ctx, dsn))
		if mode == "pgx-from-pool" {
			db = stdlib.OpenDBFromPool(pool)
		} else {
			db = sql.OpenDB(stdlib.GetPoolConnector(pool))
		}
	}
	if pool != nil {
		defer pool.Close()
	}
	if db != nil {
		defer db.Close()
	}
	input := bufio.NewScanner(os.Stdin)
	const q = "select pg_backend_pid()"
	for range 2 {
		var pid int
		switch {
		case db != nil:
			c := must(db.Conn(ctx))
			defer c.Close()
			check(c.QueryRowContext(ctx, q).Scan(&pid))
		case pool != nil:
			c := must(pool.Acquire(ctx))
			defer c.Release()
			check(c.QueryRow(ctx, q).Scan(&pid))
		case mode == "pgx-connect" || mode == "pgx-options" || cfg != nil:
			var c *pgx.Conn
			switch mode {
			case "pgx-connect":
				c = must(pgx.Connect(ctx, dsn))
			case "pgx-options":
				c = must(pgx.ConnectWithOptions(ctx, dsn, pgx.ParseConfigOptions{}))
			default:
				c = must(pgx.ConnectConfig(ctx, cfg))
			}
			defer c.Close(ctx)
			check(c.QueryRow(ctx, q).Scan(&pid))
		case mode == "wire-connect" || mode == "wire-options" || wire != nil:
			var c *pgconn.PgConn
			switch mode {
			case "wire-connect":
				c = must(pgconn.Connect(ctx, dsn))
			case "wire-options":
				c = must(pgconn.ConnectWithOptions(ctx, dsn, pgconn.ParseConfigOptions{}))
			default:
				c = must(pgconn.ConnectConfig(ctx, wire))
			}
			defer c.Close(ctx)
			pid = int(c.PID())
		default:
			var c driver.Conn
			switch mode {
			case "pq-open":
				c = must(pq.Open(dsn))
			case "pq-driver":
				c = must(pq.Driver{}.Open(dsn))
			case "pq-dial":
				c = must(pq.DialOpen(dialer{}, dsn))
			case "pgx-driver":
				c = must(stdlib.GetDefaultDriver().Open(dsn))
			default:
				c = must(connector.Connect(ctx))
			}
			defer c.Close()
			rows := must(c.(driver.QueryerContext).QueryContext(ctx, q, nil))
			vals := make([]driver.Value, 1)
			check(rows.Next(vals))
			check(rows.Close())
			must(fmt.Sscan(fmt.Sprint(vals[0]), &pid))
		}
		fmt.Println(pid)
		if !input.Scan() {
			return
		}
	}
}
