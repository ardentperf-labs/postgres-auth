let url = In_channel.with_open_bin (Sys.getenv "DATABASE_URL_FILE") In_channel.input_all

let () =
  let held = Array.init 2 (fun _ ->
    let conn = new Postgresql.connection ~conninfo:url () in
    Printf.printf "%d\n%!" conn#backend_pid;
    ignore (read_line ());
    conn) in
  Array.iter (fun c -> c#finish) held
