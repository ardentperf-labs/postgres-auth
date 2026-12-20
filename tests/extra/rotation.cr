require "pg"
if ENV["DIRECT"] == "yes"
  held = [] of DB::Connection
  2.times do
    client = DB.connect(ENV["DATABASE_URL"])
    held << client
    puts client.scalar("select pg_backend_pid()")
    STDOUT.flush
    gets
  end
  held.each(&.close)
  exit
end
DB.open(ENV["DATABASE_URL"]) do |db|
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
