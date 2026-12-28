require 'pg'
require 'connection_pool'

url = File.read(ENV.fetch('DATABASE_URL_FILE'))
pool = ConnectionPool.new(size: 2) { PG.connect(url) }
def report(client)
  puts client.backend_pid
  STDOUT.flush
  STDIN.gets
end
if ENV["DIRECT"] == "yes"
  PG.connect(url) do |first|
    report(first)
    PG.connect(url) { |second| report(second) }
  end
  exit
end
pool.with do |first|
  report(first)
  Thread.new { pool.with { |second| report(second) } }.value
end
pool.shutdown(&:close)
