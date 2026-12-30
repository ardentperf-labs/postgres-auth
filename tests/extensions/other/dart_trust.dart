import 'dart:io';

import 'package:postgres/postgres.dart';

import '../../extra/rotation.dart' show report;

Future<void> main() async {
  final port = Platform.environment['PORT']!;
  final pool = Pool.withUrl(
    'postgresql://reader@127.0.0.1:$port/postgres?sslmode=verify-full'
    '&sslrootcert=ca.crt&sslcert=a.crt&sslkey=a.key&max_connection_count=2',
  );
  ConnectionSettings current() => ConnectionSettings(
    sslMode: SslMode.verifyFull,
    securityContext: SecurityContext()
      ..setTrustedCertificates('root.crt')
      ..useCertificateChain('a.crt')
      ..usePrivateKey('a.key'),
  );

  await pool.withConnection((first) async {
    await report(first);
    try {
      await pool.withConnection(report, settings: current());
    } catch (error) {
      if (!error.toString().contains('Bad server certificate')) rethrow;
      print('untrusted');
      stdin.readLineSync();
    }
  }, settings: current());
  await pool.close();
}
