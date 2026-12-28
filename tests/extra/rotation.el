;;; -*- lexical-binding: t; -*-
(require 'pq)
(let ((held nil)
      (url (with-temp-buffer
             (insert-file-contents (getenv "DATABASE_URL_FILE"))
             (buffer-string))))
  (dotimes (_ 2)
    (push (pq:connectdb url) held)
    (princ (car (pq:query (car held) "select pg_backend_pid()")))
    (terpri)
    (read-string "")))
