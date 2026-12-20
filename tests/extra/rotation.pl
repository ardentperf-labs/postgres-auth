use strict;
use warnings;
use Mojo::Pg;
$| = 1;
my $pool = Mojo::Pg->new->dsn("dbi:Pg:dbname=postgres")->max_connections(2);
my @held;
if ($ENV{DIRECT} eq 'yes') {
    require DBI;
    for (1..2) {
        my $c=DBI->connect("dbi:Pg:dbname=postgres", "", "", {RaiseError=>1});
        push @held,$c;
        print $c->selectrow_array('select pg_backend_pid()'), "\n";
        scalar <STDIN>;
    }
    exit;
}
for (1..2) {
    my $db = $pool->db;
    push @held, $db;
    print $db->query('select pg_backend_pid()')->array->[0], "\n";
    scalar <STDIN>;
}
