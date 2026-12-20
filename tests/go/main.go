package main

import (
	"bufio"
	"context"
	"crypto/x509"
	"database/sql"
	"database/sql/driver"
	"errors"
	"fmt"
	"os"
	"strings"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/lib/pq"
)

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func main() {
	mode, port := os.Args[1], os.Args[2]
	ctx := context.Background()
	input := bufio.NewScanner(os.Stdin)
	const query = "select pg_backend_pid()"
	// snippet go-path
	dsn := "postgresql://reader@127.0.0.1:" + port + "/postgres" +
		"?sslmode=verify-full&sslrootcert=root.crt" +
		"&sslcert=client.crt&sslkey=client.key"
	// end
	if mode == "pgx-login" || strings.Contains(mode, "pass") || strings.Contains(mode, "token") {
		// snippet go-pass
		dsn = "postgresql://app@127.0.0.1:" + port + "/postgres" +
			"?sslmode=verify-full&sslrootcert=root.crt"
		// end
	}
	if mode == "pgx-passfile" {
		// snippet pgx-passfile
		dsn = "postgresql://app@127.0.0.1:" + port + "/postgres" +
			"?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass"
		// end
	}
	if os.Getenv("KEYPAIR") != "" {
		dsn += "&sslcert=client.crt&sslkey=client.key"
	}
	if strings.HasPrefix(mode, "pq-") {
		if os.Getenv("DIRECT") == "yes" {
			for i := 0; i < 2; i++ {
				conn, err := (&pq.Driver{}).Open(dsn)
				check(err)
				defer conn.Close()
				rows, err := conn.(interface {
					Query(string, []driver.Value) (driver.Rows, error)
				}).Query(query, nil)
				check(err)
				values := make([]driver.Value, 1)
				check(rows.Next(values))
				check(rows.Close())
				fmt.Println(values[0])
				input.Scan()
			}
			return
		}
		db, err := sql.Open("postgres", dsn)
		check(err)
		defer db.Close()
		for i := 0; i < 2; i++ {
			conn, err := db.Conn(ctx)
			var pqErr interface{ SQLState() string }
			if errors.As(err, &pqErr) && pqErr.SQLState() == "28P01" {
				fmt.Println("rejected")
			} else {
				check(err)
				defer conn.Close()
				var pid int
				check(conn.QueryRowContext(ctx, query).Scan(&pid))
				fmt.Println(pid)
			}
			input.Scan()
		}
		return
	}
	if os.Getenv("DIRECT") == "yes" {
		cfg, err := pgx.ParseConfig(dsn)
		check(err)
		for i := 0; i < 2; i++ {
			if strings.Contains(mode, "refresh") || os.Getenv("KEYPAIR") == "pgx-old-refresh" {
				cfg, err = pgx.ParseConfig(dsn)
				check(err)
			}
			if mode == "pgx-login" {
				data, err := os.ReadFile("login")
				check(err)
				cfg.User, cfg.Password, _ = strings.Cut(strings.TrimSuffix(string(data), "\n"), "\n")
			}
			if mode == "pgx-token" || mode == "pgx-password" {
				data, err := os.ReadFile("secret")
				check(err)
				cfg.Password = strings.TrimSuffix(string(data), "\n")
			}
			var c *pgx.Conn
			if (mode == "pgx-pass" || mode == "pgx-passfile") && os.Getenv("KEYPAIR") != "pgx-old-cert" {
				c, err = pgx.Connect(ctx, dsn)
			} else {
				c, err = pgx.ConnectConfig(ctx, cfg)
			}
			var caErr x509.UnknownAuthorityError
			var login *pgconn.PgError
			if errors.As(err, &caErr) {
				fmt.Println("untrusted")
			} else if errors.As(err, &login) && login.Code == "28P01" {
				fmt.Println("rejected")
			} else {
				check(err)
				defer c.Close(ctx)
				var pid int
				check(c.QueryRow(ctx, query).Scan(&pid))
				fmt.Println(pid)
			}
			input.Scan()
		}
		return
	}
	// snippet parse
	cfg, err := pgxpool.ParseConfig(dsn)
	check(err)
	// end
	if strings.Contains(mode, "refresh") || os.Getenv("KEYPAIR") == "pgx-old-refresh" {
		// snippet pgx-refresh
		cfg.BeforeConnect = func(ctx context.Context, c *pgx.ConnConfig) error {
			latest, err := pgx.ParseConfig(dsn)
			if err != nil {
				return err
			}
			*c = *latest
			return nil
		}
		// end
	}
	refresh := cfg.BeforeConnect
	if mode == "pgx-login" {
		// snippet pgx-login
		cfg.BeforeConnect = func(ctx context.Context, c *pgx.ConnConfig) error {
			data, err := os.ReadFile("login")
			if err != nil {
				return err
			}
			c.User, c.Password, _ = strings.Cut(strings.TrimSuffix(string(data), "\n"), "\n")
			return nil
		}
		// end
	} else if mode == "pgx-password" || mode == "pgx-token" {
		// snippet pgx-secret
		cfg.BeforeConnect = func(ctx context.Context, c *pgx.ConnConfig) error {
			secret, err := os.ReadFile("secret")
			if err != nil {
				return err
			}
			c.Password = strings.TrimSuffix(string(secret), "\n")
			return nil
		}
		// end
	}
	if refresh != nil && (mode == "pgx-login" || mode == "pgx-password") {
		login := cfg.BeforeConnect
		cfg.BeforeConnect = func(ctx context.Context, c *pgx.ConnConfig) error {
			if err := refresh(ctx, c); err != nil {
				return err
			}
			return login(ctx, c)
		}
	}
	// snippet pool
	pool, err := pgxpool.NewWithConfig(ctx, cfg)
	check(err)
	defer pool.Close()
	// end
	for i := 0; i < 2; i++ {
		c, err := pool.Acquire(ctx)
		var caErr x509.UnknownAuthorityError
		var loginErr *pgconn.PgError
		if errors.As(err, &caErr) {
			fmt.Println("untrusted")
		} else if errors.As(err, &loginErr) && loginErr.Code == "28P01" {
			fmt.Println("rejected")
		} else {
			check(err)
			defer c.Release()
			var pid int
			check(c.QueryRow(ctx, query).Scan(&pid))
			fmt.Println(pid)
		}
		input.Scan()
	}
}
