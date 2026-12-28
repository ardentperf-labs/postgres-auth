;; Exercise the public checkout and cleanup operations without holding a
;; connection across generations. The parent verifies reuse and idle counts.
(require :asdf)
(let ((*standard-output* *error-output*))
  (asdf:load-system :cl+ssl)
  (asdf:load-system :postmodern))

(defun checkout ()
  (destructuring-bind (user password) (uiop:read-file-lines "login")
    (postmodern:connect "postgres" user password "localhost"
      :port (parse-integer (uiop:getenv "PORT")) :use-ssl :full :pooled-p t)))

(let ((postmodern:*max-pool-size* 1)
      (held nil))
  (loop for command = (read-line *standard-input* nil nil) while command do
    (cond
      ((equal command "clear") (postmodern:clear-connection-pool))
      ((equal command "return") (postmodern:disconnect held) (setf held nil))
      (t (let ((postmodern:*database* (checkout)))
           (format t "~a~%" (postmodern:query "select pg_backend_pid()" :single))
           (if (equal command "hold")
               (setf held postmodern:*database*)
               (postmodern:disconnect postmodern:*database*)))))
    (when (member command '("clear" "return") :test #'equal) (write-line "done"))
    (finish-output)))
