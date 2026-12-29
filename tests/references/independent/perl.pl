use strict;
use warnings;
use DBI;
use Mojo::Pg;
$|=1;
my $url=$ENV{DATABASE_URL};
my $pool=$ENV{DIRECT} eq 'yes' ? undef : Mojo::Pg->new($url)->max_connections(2);
my @held;
for (1..2) {
    my $db=$pool ? $pool->db : DBI->connect("dbi:Pg:$url", "", "", {RaiseError=>1});
    push @held, $db;
    print($pool ? $db->query('select pg_backend_pid()')->array->[0] : $db->selectrow_array('select pg_backend_pid()'));
    print "\n";
    scalar <STDIN>;
}
