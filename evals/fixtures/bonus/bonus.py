def create_schema(db):
    db.execute("CREATE TABLE IF NOT EXISTS bonuses (operation_id TEXT NOT NULL, cents INTEGER NOT NULL)")
    db.commit()


def award(db, operation_id, cents):
    with db:
        db.execute("INSERT INTO bonuses VALUES (?, ?)", (operation_id, cents))
