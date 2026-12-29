import cats.effect.{IO, IOApp, Resource}
import org.typelevel.otel4s.trace.Tracer
import org.typelevel.otel4s.metrics.Meter
import skunk.*
import skunk.implicits.*
import skunk.codec.all.int4
import java.nio.file.{Files, Path}

object Skunk extends IOApp.Simple {
  given Tracer[IO] = Tracer.noop[IO]
  given Meter[IO] = Meter.noop[IO]

  def run: IO[Unit] = {
    val config = Session.Builder[IO]
      .withHost("127.0.0.1").withPort(sys.env("PORT").toInt)
      .withDatabase("postgres").withSSL(SSL.Trusted)
      .withCredentials(IO.blocking {
        val lines = Files.readAllLines(Path.of("login"))
        Session.Credentials(lines.get(0), Some(lines.get(1)))
      })
    def report(session: Session[IO]) =
      session.unique(sql"select pg_backend_pid()".query(int4))
        .flatMap(IO.println) *> IO.readLine.attempt.void
    val sessions = if (sys.env("DIRECT") == "yes") Resource.pure[IO, Resource[IO, Session[IO]]](config.single)
                   else config.pooled(2)
    sessions.use(open => open.use(a => report(a) *> open.use(report)))
  }
}
