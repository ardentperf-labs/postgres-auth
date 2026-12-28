(import '[com.zaxxer.hikari HikariConfig HikariDataSource])

(let [method (first *command-line-args*)
      update? (= method "update")
      config (doto (HikariConfig.)
               (.setMinimumIdle 0)
               (.setMaximumPoolSize 2)
               (.setInitializationFailTimeout -1))]
  (if update?
    (doto config
      (.setJdbcUrl (Bridge/jdbcUrl))
      (.setCredentials (Bridge/currentLogin)))
    (.setDataSource config (Bridge/credentials method)))
  (with-open [pool (HikariDataSource. config)
              initial (.getConnection pool)]
    (println (Bridge/pid initial))
    (flush)
    (when (some? (read-line))
      (when update?
        (.setCredentials (.getHikariConfigMXBean pool) (Bridge/currentLogin)))
      (with-open [replacement (.getConnection pool)]
        (println (Bridge/pid replacement))
        (flush)
        (read-line)))))
