(require '[pg.core :as pg])
(import '[java.security KeyStore]
        '[javax.net.ssl KeyManagerFactory TrustManagerFactory SSLContext])

(def context (SSLContext/getInstance "TLS"))
(defn refresh []
  (let [store (KeyStore/getInstance "PKCS12")
        pass (.toCharArray "fixture")
        keys (KeyManagerFactory/getInstance (KeyManagerFactory/getDefaultAlgorithm))
        trust (TrustManagerFactory/getInstance (TrustManagerFactory/getDefaultAlgorithm))]
    (with-open [stream (java.io.FileInputStream. "identity.p12")]
      (.load store stream pass))
    (.init keys store pass)
    (.init trust store)
    (.init context (.getKeyManagers keys) (.getTrustManagers trust) nil)))

(def config {:host "127.0.0.1" :port (Integer/parseInt (System/getenv "PORT"))
             :user "reader" :database "postgres" :ssl? true :ssl-context context
             :pool-min-size 0 :pool-max-size 2})
(defn report [c]
  (println (:pid (first (pg/query c "select pg_backend_pid() as pid"))))
  (flush)
  (read-line))
(defn check [source]
  (pg/with-connection [a source]
    (report a)
    (refresh)
    (try
      (pg/with-connection [b source] (report b))
      (catch Exception e
        (if (some #(or (instance? java.security.cert.CertPathBuilderException %)
                       (instance? java.security.cert.CertPathValidatorException %))
                  (take-while some? (iterate ex-cause e)))
          (do (println "untrusted") (flush) (read-line))
          (throw e))))))
(refresh)
(if (= "yes" (System/getenv "DIRECT"))
  (check config)
  (pg/with-pool [pool config] (check pool)))
