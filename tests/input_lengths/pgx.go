package main

import (
	"bufio"
	"context"
	"database/sql"
	"fmt"
	"os"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	_ "github.com/jackc/pgx/v5/stdlib"
)

func must[T any](v T, err error) T {
	if err != nil {
		panic(err)
	}
	return v
}
func main() {
	ctx := context.Background()
	dsn := string(must(os.ReadFile("dsn")))
	var row pgx.Row
	const query = "select pg_backend_pid()"
	switch os.Args[1] {
	case "sql":
		db := must(sql.Open("pgx", dsn))
		defer db.Close()
		row = db.QueryRowContext(ctx, query)
	case "pool":
		pool := must(pgxpool.New(ctx, dsn))
		defer pool.Close()
		row = pool.QueryRow(ctx, query)
	case "direct":
		conn := must(pgx.Connect(ctx, dsn))
		defer conn.Close(ctx)
		row = conn.QueryRow(ctx, query)
	}
	var pid int
	if err := row.Scan(&pid); err != nil {
		panic(err)
	}
	fmt.Println(pid)
	bufio.NewReader(os.Stdin).ReadByte()
}
