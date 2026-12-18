---
name: ccs-messaging-queues
description: Messaging standard for Kafka, RabbitMQ, Pub/Sub, SQS and others - delivery semantics, idempotency, ordering, DLQs, schemas. Use for queues or event streams.
---

# Messaging and Queues

Brokers make systems decoupled and resilient, and make bugs asynchronous. Assume every message can arrive late, twice, out of order, or malformed.

## When to use

- Publishing events, sending commands through queues, consuming streams.
- Designing topics, partitions, subscriptions, DLQs.
- Diagnosing duplicate processing, lost messages, ordering issues or consumer lag.

## Choosing a broker

| Need | Good fit |
| --- | --- |
| High-throughput ordered event log, replay, stream processing | Kafka (Confluent, MSK, Redpanda), Kinesis, Event Hubs, Pub/Sub with ordering keys |
| Task queues, work distribution, routing patterns | RabbitMQ, SQS, Service Bus queues, Cloud Tasks |
| Managed fan-out pub/sub with minimal operations | Google Pub/Sub, SNS + SQS, Service Bus topics, EventBridge |
| Low-latency lightweight messaging | NATS (JetStream for persistence) |
| Small-scale streams already on Redis | Redis Streams (with persistence configured) |

Use the cloud's managed service by default; self-host Kafka or RabbitMQ only with an ADR and an operating team.

## Message types

| Type | Meaning | Naming | Consumers |
| --- | --- | --- | --- |
| Event | A fact that happened; immutable | Past tense: `order.placed` | Zero to many; publisher does not know them |
| Command | A request to do something | Imperative: `send-invoice-email` | Exactly one logical consumer |
| Query/reply | Request with response over messaging | Rare; prefer HTTP/gRPC | One |

## Message envelope

Use CloudEvents or an equivalent envelope with:

```json
{
  "specversion": "1.0",
  "id": "01JF3Q6Z8Y2K4M7N9P0R1S2T3U",
  "source": "billing-api",
  "type": "billing.invoice.issued",
  "subject": "inv_01JF3Q...",
  "time": "2026-12-11T08:15:30Z",
  "datacontenttype": "application/json",
  "dataschema": "https://schemas.example.com/billing/invoice-issued/v1.json",
  "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
  "correlationid": "req_7f3c",
  "data": { "invoiceId": "inv_01JF3Q...", "tenantId": "t_42", "amountMinor": 150000, "currency": "INR" }
}
```

- Unique `id` per message (used for dedupe).
- Payload holds what typical consumers need, by ID plus essentials; no secrets; personal data only if necessary and allowed.
- Size limits: keep messages under 256 KB and ideally a few KB, well below broker limits (Kafka default `message.max.bytes` about 1 MB, SQS 1 MiB, Pub/Sub 10 MB, Service Bus Standard 256 KB); put large payloads in object storage and send a reference.

## Delivery semantics

- Assume **at-least-once** delivery everywhere. Exactly-once is only achievable within specific systems (Kafka transactions inside Kafka) and still requires idempotent side effects outside them.
- **Idempotent consumers are mandatory**: dedupe by message `id` in an inbox table with a unique constraint, or make the operation naturally idempotent (upsert by business key, conditional update by version).
- Acknowledge (commit offset, ack, delete) **only after** processing and persisting results.

## Ordering

- Global ordering does not scale; design for per-key ordering.
- Use a partition/ordering key equal to the aggregate ID (`orderId`) so events for one entity stay ordered.
- Consumers must still tolerate out-of-order and duplicate events: include a sequence number or version, and ignore stale updates.
- Increasing partitions in Kafka changes key-to-partition mapping; plan partition counts up front. Consumer parallelism is capped by the partition count.

## Retries, DLQs and poison messages

1. Distinguish transient errors (timeouts, 503, locks) from permanent errors (validation failure, unknown schema, business rule violation).
2. Transient: retry with exponential backoff and jitter, capped attempts (for example 5 to 10), using broker features (SQS visibility timeout, Pub/Sub retry policy, RabbitMQ delayed retry queues, Kafka retry topics).
3. Permanent or exhausted: route to a **dead-letter queue/topic** with the error reason, attempt count and original metadata.
4. Alert on DLQ depth > 0 for critical flows; triage within a defined SLA.
5. Provide tooling to inspect, fix and replay DLQ messages safely (idempotency makes replay safe).
6. Never block a partition forever on one poison message; move it aside.

## Backpressure and flow control

- Bound in-flight messages per consumer (prefetch/QoS in RabbitMQ, `max.poll.records`, Pub/Sub flow control settings).
- Scale consumers on lag or queue depth (KEDA, managed autoscaling), within downstream capacity.
- Shed or defer non-critical work under load.

## Transactional outbox and inbox

Producer side (no lost or phantom events):

```sql
BEGIN;
UPDATE invoices SET status = 'ISSUED' WHERE id = :id;
INSERT INTO outbox (id, aggregate_id, event_type, payload, created_at)
VALUES (:event_id, :id, 'billing.invoice.issued', :payload, now());
COMMIT;
-- A relay (Debezium CDC or a poller) publishes outbox rows, then marks them sent.
```

Consumer side:

```sql
INSERT INTO inbox (message_id, received_at) VALUES (:message_id, now())
ON CONFLICT (message_id) DO NOTHING;
-- If a row was inserted, process the message in the same transaction; otherwise skip as duplicate.
```

## Schemas and evolution

- Register schemas (Confluent Schema Registry, Apicurio, Pub/Sub schemas, Glue Schema Registry) with compatibility mode **BACKWARD** (or FULL for shared topics).
- Allowed: add optional fields with defaults. Not allowed in place: remove required fields, rename, change types or meaning. For breaking changes, publish a new versioned topic or event type and run both until consumers migrate.
- Avro or Protobuf for high-volume streams; JSON Schema for lower volume or broad interoperability.
- Consumers ignore unknown fields (tolerant reader).

## Kafka specifics

- Target Kafka 4.x: ZooKeeper mode was removed in 4.0 (KRaft only), so clusters still on ZooKeeper must migrate to KRaft on 3.x before upgrading to any 4.x release. Brokers need Java 17 and clients Java 11 or newer.
- Producers: `acks=all` and `enable.idempotence=true` (both the defaults since Kafka 3.0; set them explicitly so config review shows intent), `linger.ms` (default 5 since 4.0) and compression (`zstd`/`lz4`).
- Topics: replication factor 3, `min.insync.replicas=2`, retention set by use case; compacted topics for latest-state-per-key.
- Consumers: disable auto-commit when processing must complete before commit; commit after processing; handle rebalances (the KIP-848 protocol, `group.protocol=consumer`, is GA in 4.0 with server-side assignment; on the classic protocol use the cooperative sticky assignor); keep processing per poll under `max.poll.interval.ms`.
- Share groups (KIP-932, production-ready in 4.2) give queue semantics with per-record acknowledgement and no partition-bound parallelism; consider them for work queues instead of running a second broker, and keep DLQ and idempotency rules unchanged.
- Monitor consumer lag per group and partition.

## RabbitMQ specifics

- Durable queues, persistent messages, publisher confirms, manual acks.
- Quorum queues (or streams) for durability; classic mirrored queues were removed in RabbitMQ 4.0.
- Dead-letter exchanges with TTL-based delayed retries.
- One channel per thread; reuse connections.

## Cloud queue specifics

- **SQS**: visibility timeout greater than max processing time (extend it with `ChangeMessageVisibility` for long jobs); long polling; redrive policy to DLQ; FIFO queues with message group IDs when order matters.
- **Pub/Sub**: ack deadline extension for long processing, ordering keys, exactly-once delivery option within Pub/Sub where needed, dead-letter topics, retry policy.
- **Service Bus**: sessions for ordering, max delivery count to DLQ, duplicate detection window.

## Security

- Authenticate producers and consumers with workload identity or per-service credentials; least-privilege topic/queue permissions (publish vs subscribe).
- TLS in transit; encryption at rest (CMEK where required).
- Validate every consumed message against its schema; treat payloads as untrusted input.
- Do not put secrets in messages; minimize personal data and respect retention.

## Monitoring

- Producer: publish rate, errors, latency.
- Broker: queue depth, oldest message age, partition skew, storage.
- Consumer: processing rate, errors, lag/backlog, processing duration, DLQ depth, redelivery count.
- Trace context propagated in message headers; logs include message ID and correlation ID.

## Testing

- Unit-test handlers with in-memory messages including duplicates, out-of-order and malformed cases.
- Integration-test with Testcontainers (Kafka, RabbitMQ, LocalStack, Pub/Sub emulator).
- Contract-test schemas against the registry in CI.

## Review checklist

- [ ] Correct message type (event vs command) and naming.
- [ ] Envelope with unique ID, type, time, trace context; payload minimal and schema-registered.
- [ ] Consumer idempotent; ack after processing; ordering key chosen deliberately.
- [ ] Retry with backoff, DLQ with alerting and replay tooling.
- [ ] Outbox for events tied to database changes.
- [ ] Lag, DLQ and error metrics with alerts.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "The broker guarantees exactly-once." | Not end to end. Make consumers idempotent. |
| "We publish after commit, it is fine." | A crash between commit and publish loses the event. Use the outbox. |
| "Retry forever until it works." | Poison messages block partitions and burn money. Cap retries, then DLQ. |
| "Ordering does not matter here." | Until a `cancelled` event is processed before `created`. Key by aggregate and version your updates. |
