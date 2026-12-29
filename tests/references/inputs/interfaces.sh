#!/bin/bash
# Run inside isolated test runner via bash /audit/interfaces.sh
set -eu
root="$PWD"
export ERL_LIBS="$PWD/tests/extra/bin" ERL_FLAGS='+S 2:2' XDG_CACHE_HOME="$PWD/tests/extra/bin/cache"
export LUA_PATH="$PWD/tests/extra/bin/sources/pgmoon/?.lua;$PWD/tests/extra/bin/sources/pgmoon/?/init.lua;;"
export CANDIDATE='postgresql://app@127.0.0.1:65123/postgres?passfile=pgpass&sslmode=verify-full&sslrootcert=root.crt'
export KEYWORDS='host=127.0.0.1 port=65123 dbname=postgres user=app passfile=pgpass sslmode=verify-full sslrootcert=root.crt'
sbcl --script /dev/stdin <<'LISP'
(require :asdf)
(let ((*standard-output* *error-output*))
  (asdf:load-system :cl+ssl)
  (asdf:load-system :postmodern))
(dolist (fn '(postmodern:connect postmodern:connect-toplevel cl-postgres:open-database))
  (dolist (kind '("CANDIDATE" "KEYWORDS"))
    (handler-case (progn (funcall fn (uiop:getenv kind)) (error "Unexpected success"))
      (program-error (e) (format t "Common Lisp ~a ~a: ~a~%" fn kind e)))))
LISP
elixir -e '
for kind <- ["CANDIDATE","KEYWORDS"] do
  try do
    Postgrex.start_link(System.fetch_env!(kind))
    raise "unexpected success"
  rescue
    e in [FunctionClauseError,ArgumentError] -> IO.puts("Elixir Postgrex #{kind}: #{Exception.message(e)}")
  end
end'
erl -noshell -eval '
application:ensure_all_started(epgsql),
lists:foreach(fun(Kind) ->
  lists:foreach(fun(Arg) ->
    try epgsql:connect(Arg) of Other -> error({unexpected,Other})
    catch error:Why:Stack -> [{Mod,Func,_,_}|_] = Stack, io:format("Erlang epgsql ~p string=~p: ~p (~p:~p)~n",[Kind,is_list(Arg), Why,Mod,Func])
    end
  end,[os:getenv(Kind),list_to_binary(os:getenv(Kind))])
end,["CANDIDATE","KEYWORDS"]), halt().'
lua5.4 - <<'LUA'
for _,k in ipairs({"CANDIDATE","KEYWORDS"}) do
 local token=os.getenv(k)
 for _,t in ipairs({"Postgres","PostgresPool"}) do
  local run, res=pcall(function()
    local obj=(t=="Postgres" and require("pgmoon").Postgres or require("pgmoon.pool").PostgresPool)(token)
    print("Lua pgmoon",k,t,"host",tostring(obj.config.host),"port",tostring(obj.config.port),"dbname",tostring(obj.config.database),"passfile",tostring(obj.config.passfile))
    return obj.config.port ~= 65123 and obj.config.passfile == nil
  end)
  if run then assert(res) else print("Lua pgmoon",k,t,res) end
 end
end
LUA
export PYTHONPATH="$root/tests"
python /audit/pg8000_check.py
