require "bundler/setup"
require "json"
require "pg"

GROUP, MODE, METHOD = ARGV
OPTIONS = {
  host: "127.0.0.1", port: Integer(ENV.fetch("PORT")), dbname: "postgres",
  sslmode: "verify-full", sslrootcert: "root.crt", connect_timeout: 5,
}.freeze

def current_credentials
  if METHOD == "cert"
    stage = File.read("stage").strip
    { user: "reader", sslcert: "#{stage}.crt", sslkey: "#{stage}.key" }
  else
    login = JSON.parse(File.read("login.json"))
    { user: login.fetch("user"), password: login.fetch("password") }
  end
end

def first_checkout(pid)
  puts pid
  STDOUT.flush
  STDIN.gets
end

def second_checkout(pid)
  puts pid
  STDOUT.flush
  STDIN.read
end

def active_record_config
  case MODE
  when "passfile" then { username: "app", passfile: "pgpass" }
  when "service" then { service: "rotation", passfile: "pgpass" }
  when "cert" then { username: "reader", sslcert: "client.crt", sslkey: "client.key" }
  when "provider" then {}
  else raise "unknown Active Record mode"
  end
end

def check_active_record
  require "active_record"
  adapter = "postgresql"
  if MODE == "provider"
    require "active_record/connection_adapters/postgresql_adapter"

    adapter = "credential_postgresql"
    ActiveRecord::ConnectionAdapters.register(adapter, "CredentialPostgreSQLAdapter", nil)
    Object.const_set("CredentialPostgreSQLAdapter", Class.new(ActiveRecord::ConnectionAdapters::PostgreSQLAdapter) do
      def self.new_client(params)
        super(params.merge(current_credentials))
      end
    end)
  end

  config = OPTIONS.reject { |key, _| key == :dbname }
  ActiveRecord::Base.establish_connection(
    config.merge(adapter: adapter, database: "postgres", pool: 2, checkout_timeout: 5)
      .merge(active_record_config)
  )
  pool = ActiveRecord::Base.connection_pool
  first = pool.checkout
  if first_checkout(first.select_value("select pg_backend_pid()"))
    second = pool.checkout
    second_checkout(second.select_value("select pg_backend_pid()"))
  end
ensure
  pool&.checkin(second) if second
  pool&.checkin(first) if first
  pool&.disconnect!
end

def check_connection_pool
  require "connection_pool"
  pool = ConnectionPool.new(size: 2, timeout: 5) do
    PG.connect(OPTIONS.merge(current_credentials))
  end
  pool.with do |first|
    if first_checkout(first.backend_pid)
      # A nested checkout on one thread returns that thread's existing lease.
      Thread.new do
        pool.with { |second| second_checkout(second.backend_pid) }
      end.value
    end
  end
ensure
  pool&.shutdown(&:close)
end

case GROUP
when "ar" then check_active_record
when "ruby" then check_connection_pool
else raise "unknown Ruby pool"
end
