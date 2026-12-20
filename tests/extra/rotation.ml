let () =
  let held = Array.init 2 (fun _ ->
    let conn = new Postgresql.connection ~conninfo:(Sys.getenv "DATABASE_URL") () in
    Printf.printf "%d\n%!" conn#backend_pid;
    ignore (read_line ());
    conn) in
  Array.iter (fun c -> c#finish) held
