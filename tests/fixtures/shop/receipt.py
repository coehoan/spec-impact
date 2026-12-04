def shipping_line(db, order_id):
    (fee,) = db.execute(
        "SELECT shipping_fee_krw FROM orders WHERE id = ?", (order_id,)
    ).fetchone()
    return f"Shipping: {fee:,} KRW"
