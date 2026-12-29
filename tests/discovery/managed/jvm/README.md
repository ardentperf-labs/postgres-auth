# Independent JVM clients

Run `CASES="jasync skunk pg2" docker buildx bake managed` for the [original checks](../expanded/check.py). Run `docker buildx bake jvm` for the [TLS and password length checks](check.py). Both targets are in the standard test suite.

The password checks open direct and pooled connections with 8 KiB, 64 KiB and 1 MiB passwords. TLS checks hold the first session open, replace the PKCS#12 file and verify a new backend. For server CA rotation, the control leaves the old trust anchor in place and must reject the alternate server. Client certificates have serials 101 and 202.

[Skunk](Tls.scala) tests a keystore path and, separately, a shared Java SSLContext. [PG2](tls.clj) uses the shared context. Application code loads new key and trust managers and calls SSLContext.init before the next physical connection. This tests sequential reconnects on the fixture JVM. It does not establish concurrent update behavior or invalidate existing sessions.

## PG2 pool

Review the [0.1.54 source archive](https://repo.clojars.org/com/github/igrishaev/pg2-core/0.1.54/pg2-core-0.1.54.jar) pinned in [jars.lock](../expanded/jars.lock). It includes Java and Clojure source. In `pg/core.clj`, `with-pool` builds one pool. In `org/pg/Pool.java`, the pool holds a final Config and calls Connection.connect(config) when allocating a connection. borrowConnection() takes no arguments. In `org/pg/Config.java`, username and password are strings in the immutable configuration record. The builder setters precede pool creation. Neither a credential supplier nor a runtime login setter is exposed by this pool. The [login controls](../expanded/pg2.clj) leave the map fixed and stay outside the rotation matrix. The supplied SSLContext is mutable.
