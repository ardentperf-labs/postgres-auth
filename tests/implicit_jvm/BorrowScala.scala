object BorrowScala extends App {
  Checkout.run(args, new Checkout.Borrow {
    def open(ds: javax.sql.DataSource, user: String, pass: String): java.sql.Connection =
      if (user == null) ds.getConnection() else ds.getConnection(user, pass)
  })
}
