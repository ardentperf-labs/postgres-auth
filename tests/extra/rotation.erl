-module(rotation).
-export([main/0,start_link/1]).

start_link(_) ->
    TLS = [{verify,verify_peer}, {server_name_indication,"localhost"},
           {cacertfile,"root.crt"}],
    Cert = os:getenv("METHOD") == "cert",
    Options = case Cert orelse os:getenv("KEYPAIR") /= false of
        true ->
            case os:getenv("CLEAR_PEM") of
                "yes" -> ssl:clear_pem_cache();
                _ -> ok
            end,
            [{certfile,"client.crt"}, {keyfile,"client.key"} | TLS];
        false -> TLS
    end,
    {User, Password} = case Cert of
        true -> {"reader", ""};
        false ->
            {ok, Data} = file:read_file("login"),
            [Role, Secret, ""] = string:split(binary_to_list(Data), "\n", all),
            {Role, Secret}
    end,
    epgsql:connect("127.0.0.1", User, Password,
        [{port,list_to_integer(os:getenv("TEST_PORT"))},
         {database,"postgres"},{ssl,required},{ssl_opts,Options}]).

main() ->
    application:ensure_all_started(epgsql),
    Direct = os:getenv("DIRECT") == "yes",
    Pool = case Direct of
        true -> none;
        false -> {ok,P} = poolboy:start_link([{worker_module,?MODULE},{size,0},{max_overflow,2}], []), P
    end,
    Held = [begin
        %% Let the test harness enforce its login deadline. The default five-second
        %% checkout can expire while a new worker authenticates a long password.
        Client = case Direct of
            true -> {ok,C}=start_link([]), C;
            false -> poolboy:checkout(Pool, true, infinity)
        end,
        io:format("~p~n",[epgsql:get_backend_pid(Client)]),
        io:get_line(""),
        Client
    end || _ <- [1,2]],
    case Direct of
        true -> [epgsql:close(Conn) || Conn <- Held];
        false -> [poolboy:checkin(Pool,Conn) || Conn <- Held], poolboy:stop(Pool)
    end.
