def order_label(order):
    if order["status"] == "CANCELLED":
        return "Order withdrawn"
    return "Order in progress"
