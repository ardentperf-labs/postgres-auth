require "bundler/setup"
require "json"
require "pg"

GROUP, MODE, METHOD = ARGV
OPTIONS = {
  host: "127.0.0.1", port: Integer(ENV.fetch("PORT")), dbname: "postgres",
  sslmode: "verify-full", sslrootcert: "root.crt", connect_timeout: 5,
}.freeze

def current_credentials
  stage = File.read("stage").strip
  File.open("callbacks", "a") { |trace| trace.puts(stage) }
  if METHOD == "cert"
    { user: "reader", sslcert: "#{stage}.crt", sslkey: "#{stage}.key" }
  elsif METHOD == "trust"
    root = stage == "a" ? "ca.crt" : "other.crt"
    { user: "reader", sslcert: "a.crt", sslkey: "a.key", sslrootcert: root }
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

def second_checkout(result)
  puts result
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

def boot_active_record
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
end

def boot_rails
  ENV["RAILS_ENV"] = "test"
  ENV.delete("DATABASE_URL")
  ENV.delete("PRIMARY_DATABASE_URL")
  ENV["DATABASE_URL"] = "postgresql://app@127.0.0.1:#{OPTIONS[:port]}/postgres" if MODE == "url"
  require "rails"
  require "active_record/railtie"

  # Let the railtie read ERB, merge DATABASE_URL and establish the pool.
  # The temporary cluster directory is also the root of this test app.
  FileUtils.mkdir_p("config")
  File.write("config/database.yml", ENV.fetch("RAILS_DATABASE_YAML"))
  app = Class.new(Rails::Application) do
    config.root = Dir.pwd
    config.load_defaults 8.1
    config.eager_load = false
    config.logger = Logger.new(File::NULL)
  end
  app.initialize!
  config = ActiveRecord::Base.connection_db_config.configuration_hash
  unless config[:pool] == 2 && config[:sslmode] == "verify-full"
    raise "Unexpected Rails database configuration"
  end
  case MODE
  when "service"
    raise "Unexpected explicit username" if config[:username]
  when "url"
    raise "URL did not override YAML" unless config[:username] == "app"
  when "erb"
    raise "ERB did not load the initial password" unless config[:password] == File.read("secret").strip
  when "passfile"
    raise "Unexpected explicit password" if config[:password]
  end
end

def check_active_record
  GROUP == "rails" ? boot_rails : boot_active_record
  pool = ActiveRecord::Base.connection_pool
  first = pool.checkout
  if first_checkout(first.select_value("select pg_backend_pid()"))
    if MODE == "erb"
      current = File.read("secret").strip
      raise "Expected a different replacement password" if pool.db_config.configuration_hash[:password] == current
    end
    begin
      second = pool.checkout
      second_checkout(second.select_value("select pg_backend_pid()"))
    rescue ActiveRecord::ConnectionNotEstablished, PG::ConnectionBad => error
      if METHOD == "trust" && error.message.match?(/certificate verify failed/i)
        second_checkout("untrusted")
      elsif METHOD == "password" && error.message.include?("password authentication failed")
        second_checkout("rejected")
      else
        raise
      end
    end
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
      rescue PG::ConnectionBad => error
        raise unless METHOD == "trust" && error.message.match?(/certificate verify failed/i)
        second_checkout("untrusted")
      end.value
    end
  end
ensure
  pool&.shutdown(&:close)
end

case GROUP
when "ar", "rails" then check_active_record
when "ruby" then check_connection_pool
else raise "unknown Ruby pool"
end
