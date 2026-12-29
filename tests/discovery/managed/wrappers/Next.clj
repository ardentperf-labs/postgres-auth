(require '[next.jdbc :as jdbc] '[hikari-cp.core :as h] '[clojure.string :as str])
(import '[com.zaxxer.hikari HikariCredentialsProvider])

(defn spec [url]
  (let [uri (java.net.URI. (subs url 5))
        props (into {} (for [pair (str/split (.getQuery uri) #"&")
                             :let [[k v] (str/split pair #"=")]]
                         [(keyword k) v]))]
    (merge {:dbtype "postgresql" :dbname "postgres"
            :host "127.0.0.1" :port (.getPort uri)} props)))

(defn install-provider [config]
  (.setCredentialsProvider config
    (reify HikariCredentialsProvider
      (getCredentials [_] (Bridge/currentLogin)))))

(defn datasource [mode url]
  (let [options {:jdbc-url url :maximum-pool-size 2
                 :minimum-idle 0 :connection-timeout 3000}]
    (case mode
      "url" (jdbc/get-datasource url)
      "map" (jdbc/get-datasource (spec url))
      "conf" (h/make-datasource options)
      ("hook" "partial" "hikari")
      (h/make-datasource (assoc options :configure install-provider))
      "tomcat" (doto (org.apache.tomcat.jdbc.pool.DataSource.)
                 (.setUrl url) (.setDriverClassName "org.postgresql.Driver")
                 (.setAlternateUsernameAllowed true)
                 (.setInitialSize 0) (.setMinIdle 0) (.setMaxIdle 2) (.setMaxActive 2))
      "c3p0" (doto (com.mchange.v2.c3p0.ComboPooledDataSource.)
               (.setJdbcUrl url) (.setInitialPoolSize 0) (.setMinPoolSize 0)
               (.setMaxPoolSize 2) (.setAcquireIncrement 1)))))

(defn acquire [mode ds]
  (case mode
    ("tomcat" "c3p0" "hikari")
    (let [login (Bridge/currentLogin)]
      (jdbc/get-connection ds {:user (.getUsername login) :password (.getPassword login)}))
    "partial" (jdbc/get-connection ds {:user "invalid_user"})
    (jdbc/get-connection ds)))

(defn report [c]
  (println (Bridge/pid c))
  (flush)
  (read-line))

(let [mode (first *command-line-args*)
      url (if (#{"url" "map" "conf"} mode) (slurp "dsn") (Bridge/jdbcUrl))
      ds (datasource mode url)]
  (try
    (with-open [a (acquire mode ds)]
      (report a)
      (with-open [b (acquire mode ds)] (report b)))
    (when (= mode "c3p0") (spit "user-pools" (.getNumUserPools ds)))
    (finally (when (instance? java.lang.AutoCloseable ds) (.close ds)))))
