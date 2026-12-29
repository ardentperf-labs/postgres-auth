// Construct long values after process launch, away from the OS argument limit.
package main

import (
	"bufio"
	"context"
	"database/sql"
	"database/sql/driver"
	"errors"
	"fmt"
	"net"
	"os"
	"strings"
	"time"

	"github.com/lib/pq"
)

type dialer struct{}

func (dialer) Dial(n, a string) (net.Conn, error) { return net.Dial(n, a) }
func (dialer) DialTimeout(n, a string, t time.Duration) (net.Conn, error) {
	return net.DialTimeout(n, a, t)
}

func must[T any](v T, err error) T {
	if err != nil {
		if errors.Is(err, bufio.ErrTooLong) {
			fmt.Println("line-too-long")
			os.Exit(1)
		}
		// Do not print driver errors containing the connection string.
		fmt.Fprintf(os.Stderr, "connection failed (%T)\n", err)
		os.Exit(1)
	}
	return v
}

func main() {
	mode, form := os.Args[1], os.Args[2]
	dsn := os.Getenv("FIXED_DSN")
	if form == "inline-uri" || form == "inline-keywords" {
		// The harness supplies unreserved ASCII only.
		password := strings.TrimSuffix(string(must(os.ReadFile("secret"))), "\n")
		dsn = strings.Replace(dsn, "@PASSWORD@", password, 1)
	}
	ctx := context.Background()
	var conn driver.Conn
	var db *sql.DB
	switch mode {
	case "open":
		conn = must(pq.Open(dsn))
	case "driver":
		conn = must(pq.Driver{}.Open(dsn))
	case "dial":
		conn = must(pq.DialOpen(dialer{}, dsn))
	case "sql":
		db = must(sql.Open("postgres", dsn))
	case "connector", "opendb", "config", "configdb":
		var c *pq.Connector
		if mode == "config" || mode == "configdb" {
			cfg := must(pq.NewConfig(dsn))
			if form == "field" {
				cfg.Password = strings.TrimSuffix(string(must(os.ReadFile("secret"))), "\n")
			}
			c = must(pq.NewConnectorConfig(cfg))
		} else {
			c = must(pq.NewConnector(dsn))
		}
		if mode == "opendb" || mode == "configdb" {
			db = sql.OpenDB(c)
		} else {
			conn = must(c.Connect(ctx))
		}
	default:
		panic("unexpected mode")
	}
	const query = "select pg_backend_pid()"
	if db != nil {
		defer db.Close()
		var pid int
		must(0, db.QueryRowContext(ctx, query).Scan(&pid))
		fmt.Println(pid)
	} else {
		defer conn.Close()
		rows := must(conn.(driver.QueryerContext).QueryContext(ctx, query, nil))
		defer rows.Close()
		values := make([]driver.Value, 1)
		must(0, rows.Next(values))
		fmt.Println(values[0])
	}
	bufio.NewReader(os.Stdin).ReadByte()
}
