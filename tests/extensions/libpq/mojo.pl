use strict;
use warnings;
use Mojo::Pg;

{
    package CredentialPool;
    use Mojo::Base 'Mojo::Pg';

    has method => 'password';

    sub dsn {
        my ($self) = @_;
        my $dsn = "dbi:Pg:host=127.0.0.1;port=$ENV{PORT};dbname=postgres;sslmode=verify-full;sslrootcert=root.crt";
        if ($self->method eq 'cert') {
            open my $file, '<', 'stage' or die "Could not read stage: $!";
            chomp(my $stage = <$file>);
            $self->username('reader');
            return "$dsn;sslcert=$stage.crt;sslkey=$stage.key";
        }
        open my $file, '<', 'login' or die "Could not read login: $!";
        chomp(my $user = <$file>);
        chomp(my $password = <$file>);
        $self->username($user)->password($password);
        return $dsn;
    }
}

$| = 1;
my $pool = CredentialPool->new->method($ARGV[0])->max_connections(2);
my @held;
for (1..2) {
    my $db = $pool->db;
    push @held, $db;
    print $db->query('SELECT pg_backend_pid()')->array->[0], "\n";
    last unless defined <STDIN>;
}
