def send_cart_preview(cart, publish):
    publish("cart.preview", {"subtotal_krw": cart["subtotal_krw"]})
