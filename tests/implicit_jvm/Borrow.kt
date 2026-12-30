fun main(args: Array<String>) = Checkout.run(args) { ds, user, pass ->
    if (user == null) ds.connection else ds.getConnection(user, pass)
}
