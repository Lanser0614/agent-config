from dataclasses import dataclass


@dataclass(frozen=True)
class Record:
    event_id: str
    offset: int
    sku: str
    quantity: int


class LocalBroker:
    """Local Kafka stand-in. The runner never commits offsets automatically."""

    def __init__(self):
        self.committed_offsets = []

    def commit(self, record):
        self.committed_offsets.append(record.offset)
