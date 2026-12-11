def create_schema(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS stock (sku TEXT PRIMARY KEY, quantity INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS processed (event_id TEXT PRIMARY KEY);
    """)


def unpack_inventory(record):
    if not record.sku or record.quantity <= 0:
        raise ValueError("invalid inventory arrival")
    return record.sku, record.quantity
