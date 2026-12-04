def place_order(db, cart):
    subtotal = cart["subtotal_krw"]
    shipping_fee = 0 if subtotal >= 50_000 else 3_000
    with db:
        order = db.execute(
            "INSERT INTO orders (subtotal_krw, shipping_fee_krw) VALUES (?, ?)",
            (subtotal, shipping_fee),
        )
    return order.lastrowid
