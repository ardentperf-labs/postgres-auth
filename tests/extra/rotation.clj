(import '[com.zaxxer.hikari HikariDataSource HikariConfig])
(defn report [conn]
  (with-open [stmt (.createStatement conn)
              rs (.executeQuery stmt "select pg_backend_pid()")]
    (.next rs)
    (println (.getInt rs 1))
    (flush)
    (read-line)))
(let [config (doto (HikariConfig.)
               (.setJdbcUrl (slurp (System/getenv "DATABASE_URL_FILE")))
               (.setMinimumIdle 0)
               (.setMaximumPoolSize 2))]
  (if (= "yes" (System/getenv "DIRECT"))
    (with-open [a (java.sql.DriverManager/getConnection (.getJdbcUrl config))]
      (report a)
      (with-open [b (java.sql.DriverManager/getConnection (.getJdbcUrl config))]
        (report b)))
    (with-open [pool (HikariDataSource. config)
              first (.getConnection pool)]
    (report first)
    (with-open [second (.getConnection pool)]
      (report second)))))
