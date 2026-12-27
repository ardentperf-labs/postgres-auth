let quote value =
  let escaped = Buffer.create (String.length value + 2) in
  Buffer.add_char escaped '\'';
  String.iter (fun c ->
    if c = '\\' || c = '\'' then Buffer.add_char escaped '\\';
    Buffer.add_char escaped c) value;
  Buffer.add_char escaped '\'';
  Buffer.contents escaped

let open_db method_name () =
  let login =
    if method_name = "cert" then
      let stage = In_channel.with_open_text "stage" input_line in
      Printf.sprintf "user=reader sslcert=%s sslkey=%s"
        (quote (stage ^ ".crt")) (quote (stage ^ ".key"))
    else
      In_channel.with_open_text "login" (fun input ->
        let user = input_line input in
        let password = input_line input in
        Printf.sprintf "user=%s password=%s" (quote user) (quote password))
  in
  let conninfo = Printf.sprintf
    "host=127.0.0.1 port=%s dbname=postgres sslmode=verify-full sslrootcert=root.crt %s"
    (quote (Sys.getenv "PORT")) login in
  Lwt.return (new Postgresql.connection ~conninfo ())

let report c =
  Printf.printf "%d\n%!" c#backend_pid;
  try ignore (read_line ()); true with End_of_file -> false

let () =
  let pool = Lwt_pool.create 2 ~dispose:(fun c -> c#finish; Lwt.return_unit)
    (open_db Sys.argv.(1)) in
  Lwt_main.run (Lwt_pool.use pool (fun first ->
    if report first then Lwt_pool.use pool (fun second -> ignore (report second); Lwt.return_unit)
    else Lwt.return_unit));
  Lwt_main.run (Lwt_pool.clear pool)
