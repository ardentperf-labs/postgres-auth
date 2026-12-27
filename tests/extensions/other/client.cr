require "pg"

def connect
  settings = {"host" => "127.0.0.1", "port" => ENV["PORT"], "dbname" => "postgres",
              "sslmode" => "verify-full", "sslrootcert" => "root.crt"}
  if ENV["METHOD"] == "cert"
    name = File.read("stage").strip
    settings.merge!({"user" => "reader", "sslcert" => name + ".crt", "sslkey" => name + ".key"})
  else
    user, password = File.read_lines("login")
    settings.merge!({"user" => user, "password" => password})
  end
  PG::Connection.new(DB::Connection::Options.new, PQ::ConnInfo.new(settings))
end

options = DB::Pool::Options.new(initial_pool_size: 0, max_pool_size: 2)
pool = DB::Pool(DB::Connection).new(options) { connect }
held = [] of DB::Connection
2.times do
  c = pool.checkout
  held << c
  puts c.scalar("select pg_backend_pid()")
  STDOUT.flush
  gets
end
held.each { |c| pool.release(c) }
pool.close
