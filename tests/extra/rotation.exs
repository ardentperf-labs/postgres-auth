Application.ensure_all_started(:ssl)
Application.ensure_all_started(:telemetry)
Application.put_env(:postgrex, :type_server_timeout, 60000, persistent: true)
Application.put_env(:postgrex, :type_server_reap_after, 180_000, persistent: true)
{:ok, _} = DBConnection.App.start(:normal, [])
{:ok, _} = Postgrex.App.start(:normal, [])

defmodule Worker do
  def start_link(_) do
    tls = [verify: :verify_peer, server_name_indication: ~c"localhost", cacertfile: ~c"root.crt"]
    auth = if System.get_env("METHOD") == "cert" do
      if System.get_env("CLEAR_PEM") == "yes", do: :ssl.clear_pem_cache()
      [username: "reader", ssl: tls ++ [certfile: ~c"client.crt", keyfile: ~c"client.key"]]
    else
      [username: "app", password: String.trim_trailing(File.read!("secret")), ssl: tls]
    end
    Postgrex.start_link([hostname: "127.0.0.1", database: "postgres",
      port: String.to_integer(System.fetch_env!("TEST_PORT"))] ++ auth)
  end
end

pool = unless System.fetch_env!("DIRECT") == "yes" do
  {:ok, pid} = :poolboy.start_link([worker_module: Worker, size: 0, max_overflow: 2], [])
  pid
end
held = for _ <- 1..2 do
  client = if pool, do: :poolboy.checkout(pool), else: elem(Worker.start_link([]), 1)
  [[pid]] = Postgrex.query!(client, "select pg_backend_pid()", []).rows
  IO.puts(pid)
  IO.gets("")
  client
end
if pool do
  Enum.each(held, &:poolboy.checkin(pool, &1))
  :poolboy.stop(pool)
else
  Enum.each(held, &GenServer.stop/1)
end
