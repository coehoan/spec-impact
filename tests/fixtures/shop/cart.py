def shipping_banner(cart):
    amount_left = 50_000 - cart["subtotal_krw"]
    if amount_left > 0:
        return f"Add {amount_left:,} KRW for free shipping."
    return "Free shipping."
