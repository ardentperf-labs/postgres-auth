import 'dart:io';
import 'package:postgres/postgres.dart';

Future<void> report(Connection c) async {
  final result = await c.execute('select pg_backend_pid()');
  print(result.first.first);
  stdin.readLineSync();
}

Future<void> main() async {
  final url = Platform.environment['DATABASE_URL']!;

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
  if(Platform.environment['DIRECT']=='yes'){
    final held=<Connection>[];
    for(var i=0;i<2;i++){
      final options=settings();
      final c=options==null ? await Connection.openFromUrl(url) :
        await Connection.open(Endpoint(host:'127.0.0.1',port:Uri.parse(url).port,database:'postgres',username:'reader'),settings:options);
      held.add(c);
      await report(c);
    }
    for(final c in held){await c.close();}
    return;
  }
  final pool = Pool.withUrl(url);
  await pool.withConnection((first) async {
    await report(first);
    await pool.withConnection(report, settings: settings());
  }, settings: settings());
  await pool.close();
}
