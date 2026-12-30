(import 'Checkout$Borrow)
(require '[next.jdbc :as jdbc])
(Checkout/run (into-array String *command-line-args*)
  (reify Checkout$Borrow
    (open [_ ds user pass]
      (if user
        (jdbc/get-connection ds {:user user :password pass})
        (jdbc/get-connection ds)))))
