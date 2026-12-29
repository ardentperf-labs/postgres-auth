import cats.effect.{IO, IOApp, Resource}
import org.typelevel.otel4s.trace.Tracer
import org.typelevel.otel4s.metrics.Meter
import skunk.*
import skunk.implicits.*
import skunk.codec.all.int4

object Tls extends IOApp.Simple {
  given Tracer[IO] = Tracer.noop[IO]
  given Meter[IO] = Meter.noop[IO]
  def run: IO[Unit] = {
    val pass = "fixture".toCharArray
    val mutableContext = sys.env.contains("REFRESH_CONTEXT")
    val context = javax.net.ssl.SSLContext.getInstance("TLS")
    def refresh = IO.blocking {
      if (mutableContext) {
        val store = java.security.KeyStore.getInstance(new java.io.File("identity.p12"), pass)
        val keys = javax.net.ssl.KeyManagerFactory.getInstance(javax.net.ssl.KeyManagerFactory.getDefaultAlgorithm)
        val trust = javax.net.ssl.TrustManagerFactory.getInstance(javax.net.ssl.TrustManagerFactory.getDefaultAlgorithm)
        keys.init(store, pass)
        trust.init(store)
        context.init(keys.getKeyManagers, trust.getTrustManagers, null)
      }
    }
    val ssl = if (mutableContext) SSL.fromSSLContext(context)
              else SSL.fromKeyStoreFile(fs2.io.file.Path("identity.p12"), pass, pass)
    val config = Session.Builder[IO]
      .withHost("127.0.0.1").withPort(sys.env("PORT").toInt)
      .withDatabase("postgres").withSSL(ssl)
      .withCredentials(IO.pure(Session.Credentials("reader", None)))
    def report(s: Session[IO]) =
      s.unique(sql"select pg_backend_pid()".query(int4)).flatMap(IO.println) *> IO.readLine.attempt.void
    val sessions = if (sys.env("DIRECT") == "yes") Resource.pure[IO, Resource[IO, Session[IO]]](config.single)
                   else config.pooled(2)
    def rejected(e: Throwable): Boolean =
      e != null && (e.isInstanceOf[java.security.cert.CertPathBuilderException] ||
        e.isInstanceOf[java.security.cert.CertPathValidatorException] || rejected(e.getCause))
    refresh *> sessions.use(open => open.use(a => report(a) *> refresh *> open.use(report).handleErrorWith {
      case e if rejected(e) => IO.println("untrusted") *> IO.readLine.attempt.void
      case e => IO.raiseError(e)
    }))
  }
}
