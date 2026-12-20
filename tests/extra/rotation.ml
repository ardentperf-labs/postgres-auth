let idle = Stack.create ()
let borrow () =
  if Stack.is_empty idle then
    new Postgresql.connection ~conninfo:(Sys.getenv "DATABASE_URL") ()
  else Stack.pop idle

let () =
  let held = Array.init 2 (fun _ ->
    let conn = if Sys.getenv "DIRECT" = "yes" then
      new Postgresql.connection ~conninfo:(Sys.getenv "DATABASE_URL") () else borrow () in
    Printf.printf "%d\n%!" conn#backend_pid;
    ignore (read_line ());
    conn) in
  Array.iter (fun c -> Stack.push c idle) held;
  Stack.iter (fun c -> c#finish) idle
