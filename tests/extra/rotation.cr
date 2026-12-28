require "pg"

def open_login : DB::Connection
  user, password = File.read_lines("login")
  params = {"host" => "127.0.0.1", "port" => ENV["TEST_PORT"],
            "dbname" => "postgres", "user" => user, "password" => password,
            "sslmode" => "verify-full", "sslrootcert" => "root.crt"}
  if ENV["KEYPAIR"]?
    params.merge!({"sslcert" => "client.crt", "sslkey" => "client.key"})
  end
  info = PQ::ConnInfo.new(params)
  PG::Connection.new(DB::Connection::Options.new, info)
end

if ENV["METHOD"] != "cert" && !ENV["PGPASSFILE"]?
  options = DB::Pool::Options.new(initial_pool_size: 0, max_pool_size: 2)
  pool = DB::Pool(DB::Connection).new(options) { open_login } unless ENV["DIRECT"] == "yes"
  held = [] of DB::Connection
  2.times do
    client = pool ? pool.checkout : open_login
    held << client
    puts client.scalar("select pg_backend_pid()")
    STDOUT.flush
    gets
  end
  held.each { |c| pool ? pool.release(c) : c.close }
  pool.try(&.close)
  exit
end

url = File.read(ENV["DATABASE_URL_FILE"])
if ENV["DIRECT"] == "yes"
  held = [] of DB::Connection
  2.times do
    client = DB.connect(url)
    held << client
    puts client.scalar("select pg_backend_pid()")
    STDOUT.flush
    gets
  end
  held.each(&.close)
  exit
end
DB.open(url) do |db|
  held = [] of DB::Connection
  2.times do
    client = db.checkout
    held << client
    puts client.scalar("select pg_backend_pid()")
    STDOUT.flush
    gets
  end
  held.each(&.release)
end
