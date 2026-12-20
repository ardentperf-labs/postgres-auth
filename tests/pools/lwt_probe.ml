let open_db () =
  Lwt.return (new Postgresql.connection ~conninfo:(Sys.getenv "DATABASE_URL") ())

let report c =
  Printf.printf "%d\n%!" c#backend_pid;
  ignore (read_line ())

let () =
  let pool = Lwt_pool.create 2 ~dispose:(fun c -> c#finish; Lwt.return_unit) open_db in
  Lwt_main.run (Lwt_pool.use pool (fun first ->
    report first;
    Lwt_pool.use pool (fun second -> report second; Lwt.return_unit)));
  Lwt_main.run (Lwt_pool.clear pool)
