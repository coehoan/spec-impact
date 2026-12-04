def cancel_subscription(db, publish, subscription_id):
    with db:
        db.execute(
            "UPDATE subscriptions SET status = 'CANCELLED' WHERE id = ?",
            (subscription_id,),
        )
    publish("subscription.changed", {"id": subscription_id, "status": "CANCELLED"})
