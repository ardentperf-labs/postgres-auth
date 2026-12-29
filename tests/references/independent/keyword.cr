require "pg"
info = PQ::ConnInfo.from_conninfo_string(File.read(ENV["DATABASE_URL_FILE"]))
  options = DB::Pool::Options.new(initial_pool_size: 0, max_pool_size: 2)
  pool = DB::Pool(DB::Connection).new(options) { PG::Connection.new(DB::Connection::Options.new, info) } unless ENV["DIRECT"] == "yes"
  held = [] of DB::Connection
  2.times do
    client = pool ? pool.checkout : PG::Connection.new(DB::Connection::Options.new, info)
    held << client
    puts client.scalar("select pg_backend_pid()")
    STDOUT.flush
    gets
  end
  held.each { |c| pool ? pool.release(c) : c.close }
  pool.try(&.close)
