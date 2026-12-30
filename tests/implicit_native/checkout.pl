use strict;
use warnings;
use DBI;
$| = 1;
while (<STDIN>) {
    open my $input, '<', 'input' or die;
    my ($dsn, $user, $password) = <$input>;
    close $input;
    chomp($dsn, $user);
    my $method = $ENV{DIRECT_CONTROL} ? 'connect' : 'connect_cached';
    my $db = DBI->$method($dsn, $user, $password // '', {PrintError=>0, RaiseError=>0});
    if (!$db) {
        die 'unexpected connection failure' unless $DBI::errstr =~ /certificate verify failed/;
        print "untrusted\n";
    } else {
        my ($pid) = $db->selectrow_array('select pg_backend_pid()');
        $db->disconnect if $ENV{DIRECT_CONTROL};
        undef $db; # Only connect_cached keeps a DBI reference.
        print "$pid\n";
    }
}
