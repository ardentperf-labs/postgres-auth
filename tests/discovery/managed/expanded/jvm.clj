(let [[group mode] *command-line-args*
      config (when-not (#{"app" "checkout"} mode)
               (case group
                 "hikari" (com.zaxxer.hikari.HikariDataSource.)
                 "dbcp" (org.apache.commons.dbcp2.BasicDataSource.)
                 "c3p0" (com.mchange.v2.c3p0.ComboPooledDataSource.)
                 "tomcat" (org.apache.tomcat.jdbc.pool.DataSource.)
                 "pgpool" (org.postgresql.ds.PGPoolingDataSource.)
                 "agroal" (io.agroal.api.configuration.supplier.AgroalDataSourceConfigurationSupplier.)))]
  (with-open [pool (Pools. (into-array String *command-line-args*) config)]
    (let [source (.-source pool)
          acquire #(if (.-checkout pool)
                     (let [login (Bridge/currentLogin)]
                       (.getConnection source (.getUsername login) (.getPassword login)))
                     (.getConnection source))]
      (with-open [a (acquire)]
        (Pools/report a)
        (with-open [b (acquire)] (Pools/report b))))))
