// A replacement pool is a separate experiment from a second checkout.
package main

import (
	"bufio"
	"database/sql"
	"fmt"
	"net/url"
	"os"
	"strings"

	_ "github.com/lib/pq"
)

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func main() {
	signal := bufio.NewScanner(os.Stdin)
	var active *sql.DB
	for i := 0; i < 2; i++ {
		login, err := os.ReadFile("login")
		check(err)
		lines := strings.Split(string(login), "\n")
		dsn := url.URL{Scheme: "postgresql", User: url.UserPassword(lines[0], lines[1]),
			Host: "127.0.0.1:" + os.Args[1], Path: "postgres", RawQuery: "sslmode=verify-full&sslrootcert=root.crt"}
		next, err := sql.Open("postgres", dsn.String())
		check(err)
		check(next.Ping())
		previous := active
		active = next
		if previous != nil {
			check(previous.Close())
		}
		var pid int
		check(active.QueryRow("select pg_backend_pid()").Scan(&pid))
		fmt.Println(pid)
		signal.Scan()
	}
	check(active.Close())
}
