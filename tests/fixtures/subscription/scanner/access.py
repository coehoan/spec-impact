def scan_allowed(db, subscription_id, today):
    row = db.execute(
        "SELECT status, paid_until FROM subscriptions WHERE id = ?",
        (subscription_id,),
    ).fetchone()
    if row is None or row["status"] == "CANCELLED":
        return False
    return today <= row["paid_until"]
