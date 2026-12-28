use strict;
use warnings;
use Mojo::Pg;

# Update the existing pool at publication time. Keep the earlier checkout
# alive so a second db call must open another physical connection.
$| = 1;
my $method = shift;
my $base = "dbi:Pg:host=127.0.0.1;port=$ENV{PORT};dbname=postgres;sslmode=verify-full";
my $pool = Mojo::Pg->new->max_connections(2);
$pool->dsn("$base;sslrootcert=root.crt");
my @held;
for my $generation (1, 2) {
    open my $stage_file, '<', 'stage' or die $!;
    chomp(my $stage = <$stage_file>);
    if ($method eq 'cert' || $method eq 'trust') {
        my $pair = $method eq 'cert' ? $stage : 'a';
        my $root = $method eq 'trust' && $stage eq 'b' ? 'other.crt' : 'ca.crt';
        $pool->username('reader');
        $pool->dsn("$base;sslrootcert=$root;sslcert=$pair.crt;sslkey=$pair.key");
    } else {
        open my $login, '<', 'login' or die $!;
        chomp(my $user = <$login>);
        chomp(my $password = <$login>);
        $pool->username($user)->password($password);
    }
    open my $trace, '>>', 'callbacks' or die $!;
    print $trace "$stage\n";
    close $trace or die $!;
    my $db = eval { $pool->db };
    if (my $error = $@) {
        die $error unless $generation == 2 && $method eq 'trust'
            && $error =~ /certificate verify failed/i;
        print "untrusted\n";
        last;
    }
    push @held, $db;
    print $db->query('SELECT pg_backend_pid()')->array->[0], "\n";
    last unless defined <STDIN>;
}
