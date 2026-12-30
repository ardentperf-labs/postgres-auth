(import 'Checkout$Borrow)
(Checkout/run (into-array String *command-line-args*)
  (reify Checkout$Borrow
    (open [_ ds user pass]
      (if user (.getConnection ds user pass) (.getConnection ds)))))
