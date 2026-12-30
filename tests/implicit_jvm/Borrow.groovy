Checkout.run(args, { ds, user, pass ->
    user == null ? ds.getConnection() : ds.getConnection(user, pass)
} as Checkout.Borrow)
