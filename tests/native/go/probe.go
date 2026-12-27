// A deployed process has a constant DSN and no credential refresh code.
package main

import (
	"bufio"
	"context"
	"crypto/x509"
	"database/sql"
	"errors"
	"fmt"
	"os"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/jackc/pgx/v5/stdlib"
	_ "github.com/lib/pq"
)

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	mode, dsn := os.Args[1], os.Args[2]
	var db *sql.DB
	var pool *pgxpool.Pool
	var cfg *pgx.ConnConfig
	var err error
	switch mode {
	case "pq":
		db, err = sql.Open("postgres", dsn)
		check(err)
		defer db.Close()
	case "sql":
		db, err = sql.Open("pgx", dsn)
		check(err)
		defer db.Close()
	case "opendb":
		cfg, err = pgx.ParseConfig(dsn)
		check(err)
		db = stdlib.OpenDB(*cfg)
		defer db.Close()
	case "pool":
		pool, err = pgxpool.New(ctx, dsn)
		check(err)
		defer pool.Close()
	case "parsed":
		cfg, err = pgx.ParseConfig(dsn)
		check(err)
	case "direct":
	default:
		panic("unknown connection mode")
	}
	input := bufio.NewScanner(os.Stdin)
	for i := 0; i < 2; i++ {
		var pid int
		const query = "select pg_backend_pid()"
		switch mode {
		case "pq", "sql", "opendb":
			var conn *sql.Conn
			conn, err = db.Conn(ctx)
			if err == nil {
				defer conn.Close()
				err = conn.QueryRowContext(ctx, query).Scan(&pid)
			}
		case "pool":
			var conn *pgxpool.Conn
			conn, err = pool.Acquire(ctx)
			if err == nil {
				defer conn.Release()
				err = conn.QueryRow(ctx, query).Scan(&pid)
			}
		default:
			var conn *pgx.Conn
			if cfg == nil {
				conn, err = pgx.Connect(ctx, dsn)
			} else {
				conn, err = pgx.ConnectConfig(ctx, cfg)
			}
			if err == nil {
				defer conn.Close(ctx)
				err = conn.QueryRow(ctx, query).Scan(&pid)
			}
		}
		if err != nil {
			var unknownCA x509.UnknownAuthorityError
			if errors.As(err, &unknownCA) {
				fmt.Println("untrusted")
				return
			}
			var failure interface{ SQLState() string }
			if errors.As(err, &failure) && failure.SQLState() == "28P01" {
				fmt.Println("rejected")
				return
			}
			panic(err)
		}
		fmt.Println(pid)
		if !input.Scan() {
			return
		}
	}
}
