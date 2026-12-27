(import '[com.zaxxer.hikari HikariConfig HikariDataSource])

(let [config (doto (HikariConfig.)
               (.setDataSource (Bridge/credentials (first *command-line-args*)))
               (.setMinimumIdle 0)
               (.setMaximumPoolSize 2)
               (.setInitializationFailTimeout -1))]
  (with-open [pool (HikariDataSource. config)
              initial (.getConnection pool)]
    (println (Bridge/pid initial))
    (flush)
    (when (some? (read-line))
      (with-open [replacement (.getConnection pool)]
        (println (Bridge/pid replacement))
        (flush)
        (read-line)))))
