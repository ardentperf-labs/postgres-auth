;;; -*- lexical-binding: t; -*-
(require 'pq)
(let ((held nil))
  (dotimes (_ 2)
    (push (pq:connectdb (getenv "DATABASE_URL")) held)
    (princ (car (pq:query (car held) "select pg_backend_pid()")))
    (terpri)
    (read-string "")))
