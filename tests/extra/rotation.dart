import 'dart:io';

import 'package:postgres/postgres.dart';

Future<void> report(Connection c) async {
  final result = await c.execute('select pg_backend_pid()');
  print(result.first.first);
  stdin.readLineSync();
}

Endpoint login(int port) {
  final lines = File('login').readAsLinesSync();
  return Endpoint(
    host: '127.0.0.1',
    port: port,
    database: 'postgres',
    username: lines.first,
    password: lines.last,
  );
}

Future<void> main() async {
  if (Platform.environment['METHOD'] != 'cert' &&
      Platform.environment['INLINE'] == null) {
    final port = int.parse(Platform.environment['TEST_PORT']!);
    SecurityContext context() {
      final context = SecurityContext()..setTrustedCertificates('root.crt');
      if (Platform.environment.containsKey('KEYPAIR')) {
        context
          ..useCertificateChain('client.crt')
          ..usePrivateKey('client.key');
      }
      return context;
    }

    final fixed = context();
    final reload = Platform.environment['KEYPAIR'] == 'dart-reload';
    ConnectionSettings options() => ConnectionSettings(
      sslMode: SslMode.verifyFull,
      securityContext: reload ? context() : fixed,
    );
    final settings = PoolSettings(
      sslMode: SslMode.verifyFull,
      maxConnectionCount: 2,
      securityContext: fixed,
    );
    if (Platform.environment['DIRECT'] == 'yes') {
      final first = await Connection.open(login(port), settings: options());
      await report(first);
      final second = await Connection.open(login(port), settings: options());
      await report(second);
      await second.close();
      await first.close();
    } else {
      final pool = Pool.withSelector(
        (_) => EndpointSelection(endpoint: login(port)),
        settings: settings,
      );
      await pool.withConnection((first) async {
        await report(first);
        await pool.withConnection(report, settings: options());
      }, settings: options());
      await pool.close();
    }
    return;
  }
  // Model a fixed URL without passing a password through the process environment.
  var url = File(Platform.environment['DATABASE_URL_FILE']!).readAsStringSync();
  if (Platform.environment['INLINE'] != null) {
    final password = Uri.encodeComponent(
      File('secret').readAsStringSync().trimRight(),
    );
    url = url.replaceFirst('password=VALUE', 'password=$password');
  }

  ConnectionSettings? settings() {
    if (Platform.environment['RELOAD'] != 'yes') return null;
    return ConnectionSettings(
      sslMode: SslMode.verifyFull,
      securityContext: SecurityContext()
        ..setTrustedCertificates('root.crt')
        ..useCertificateChain('client.crt')
        ..usePrivateKey('client.key'),
    );
  }

  if (Platform.environment['DIRECT'] == 'yes') {
    final held = <Connection>[];
    for (var i = 0; i < 2; i++) {
      final options = settings();
      final c = options == null
          ? await Connection.openFromUrl(url)
          : await Connection.open(
              Endpoint(
                host: '127.0.0.1',
                port: Uri.parse(url).port,
                database: 'postgres',
                username: Uri.parse(url).userInfo,
                password: Uri.parse(url).queryParameters['password'],
              ),
              settings: options,
            );
      held.add(c);
      await report(c);
    }
    for (final c in held) {
      await c.close();
    }
    return;
  }
  final pool = Pool.withUrl(url);
  await pool.withConnection((first) async {
    await report(first);
    await pool.withConnection(report, settings: settings());
  }, settings: settings());
  await pool.close();
}
