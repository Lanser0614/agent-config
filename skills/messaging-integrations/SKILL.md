---
name: messaging-integrations
description: Use when changing a Kafka consumer, queue job, webhook or provider call ("добавь Kafka consumer", "проверь повторную доставку", "исправь retry вебхука").
---

# Messaging and integrations

- **Kafka or queue consumer:** find the installed client in the module manifest/lockfile. Read connection and listener configuration and a neighboring consumer to identify who commits the offset or acknowledges delivery, for which records, and at what point. Trace failures before and after the durable effect. Verify that retries before success still process the record and replay after success has the intended effect exactly once.
- **Webhook:** check provider signature and replay contracts and find the recorded event or operation ID. Test duplicate and late delivery, including failure before persistence.
- **Provider mutation:** check the timeout, idempotency contract and state lookup. On an ambiguous outcome use the stable provider reference to check status before any retry with side effects.

Example: a crash after DB commit and before offset commit redelivers the record but the consumer's persisted operation key prevents a second write. A commit before persistence can lose the effect on failure.

See [event delivery](references/event-delivery.md) for ordering, batch commits and retry paths, and [external APIs](references/external-apis.md) for provider failure handling. Apply the money profile when the provider handles money.
