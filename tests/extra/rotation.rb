require 'pg'
require 'connection_pool'

pool = ConnectionPool.new(size: 2) { PG.connect(ENV.fetch('DATABASE_URL')) }
def report(client)
  puts client.backend_pid
  STDOUT.flush
  STDIN.gets
end
if ENV["DIRECT"] == "yes"
  PG.connect(ENV.fetch("DATABASE_URL")) do |first|
    report(first)
    PG.connect(ENV.fetch("DATABASE_URL")) { |second| report(second) }
  end
  exit
end
pool.with do |first|
  report(first)
  Thread.new { pool.with { |second| report(second) } }.value
end
pool.shutdown(&:close)
