# Event delivery and Kafka

- Inspect the contract and schema evolution, partition key, ordering requirements and delivery guarantees. Preserve compatible readers and writers through rollout.
- Trace the window between durable processing and ack/offset commit. A crash in that window can cause redelivery. Identify a stable event or operation key and protect effects atomically where duplicate application would be harmful. Confirm scope and expiry of any deduplication record.
- Commit offsets according to the consumer's processing model. With batching or parallel workers, avoid committing past unprocessed records. Check rebalancing, lag, backpressure and shutdown against processing time limits.
- Classify retryable, invalid and poison messages. Bound retries, carry diagnostics without sensitive payloads, and define dead-letter replay, quarantine or manual recovery only where supported. Observe lag, processing failures, duplicate hits and dead letters.
- Adopt transactional outbox when business writes and producer publication require reliable consistency through a crash. Ordinary consumer deduplication and offset management address different failure windows. Test redelivery, rollback, terminal failures and ordering where relied on.
