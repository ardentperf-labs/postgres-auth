(require '[pg.core :as pg] '[clojure.string :as str])
(defn config []
  (let [[user password] (str/split-lines (slurp "login"))]
    {:host "127.0.0.1" :port (Integer/parseInt (System/getenv "PORT"))
     :user user :password password :database "postgres"
     :ssl? true :ssl-validation :none :pool-min-size 0 :pool-max-size 2}))

(defn report [c]
  (println (:pid (first (pg/query c "select pg_backend_pid() as pid"))))
  (flush)
  (read-line))

(defn check [source]
  (pg/with-connection [a (source)]
    (report a)
    (try
      (pg/with-connection [b (source)] (report b))
      (catch Exception e
        (if (re-find #"password authentication failed" (str e))
          (do (println "rejected") (flush) (read-line))
          (throw e))))))

(if (= "yes" (System/getenv "DIRECT"))
  (check config)
  (pg/with-pool [pool (config)] (check (constantly pool))))
