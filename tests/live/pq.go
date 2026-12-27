package main

import (
	"bufio"
	"context"
	"database/sql"
	"database/sql/driver"
	"fmt"
	"os"

	"github.com/lib/pq"
)

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func main() {
	input := bufio.NewScanner(os.Stdin)
	for i := 0; i < 2; i++ {
		dsn, err := os.ReadFile("url")
		check(err)
		const query = "select pg_backend_pid()"
		if os.Getenv("DIRECT") == "yes" {
			conn, err := (&pq.Driver{}).Open(string(dsn))
			check(err)
			defer conn.Close()
			rows, err := conn.(driver.Queryer).Query(query, nil)
			check(err)
			row := make([]driver.Value, 1)
			check(rows.Next(row))
			check(rows.Close())
			fmt.Println(row[0])
		} else {
			db, err := sql.Open("postgres", string(dsn))
			check(err)
			defer db.Close()
			check(db.PingContext(context.Background()))
			var pid int
			check(db.QueryRow(query).Scan(&pid))
			fmt.Println(pid)
		}
		input.Scan()
	}
}
