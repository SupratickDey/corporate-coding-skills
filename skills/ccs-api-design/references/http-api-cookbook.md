# HTTP API Cookbook

Worked examples for common API design situations.

## 1. Create with idempotency key

```http
POST /v1/payments HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json
Idempotency-Key: 7f9c2ba4-e88f-4b3e-9a51-3d1c7a2e9b10

{ "orderId": "ord_01JF3Q", "amount": { "amount": 150000, "currency": "INR" } }
```

```http
HTTP/1.1 201 Created
Location: /v1/payments/pay_01JF3R
Content-Type: application/json

{ "id": "pay_01JF3R", "status": "CAPTURED", "orderId": "ord_01JF3Q", "amount": { "amount": 150000, "currency": "INR" }, "createdAt": "2026-12-11T08:15:30Z" }
```

A retry with the same key and body returns the same `201` response. The same key with a different body returns `422` with code `IDEMPOTENCY_KEY_REUSED`.

Server sketch:
1. Look up `(tenant_id, idempotency_key)`.
2. If found and request hash matches, return the stored status and body.
3. If found and hash differs, return 422.
3b. If found in `IN_PROGRESS` state, return 409 with `Retry-After`.
4. Otherwise insert a row in `IN_PROGRESS` state (unique constraint guards races), process, store the response, mark `COMPLETED`.

## 2. Cursor pagination

```http
GET /v1/orders?status=OPEN&limit=50&cursor=eyJjcmVhdGVkQXQiOiIyMDI2LTEyLTEwVDEwOjAwOjAwWiIsImlkIjoib3JkXzAxIn0
```

```json
{
  "data": [ { "id": "ord_01", "status": "OPEN", "createdAt": "2026-12-10T10:00:00Z" } ],
  "nextCursor": "eyJjcmVhdGVkQXQiOiIyMDI2LTEyLTA5VDA5OjAwOjAwWiIsImlkIjoib3JkXzAwIn0"
}
```

The cursor encodes the sort key of the last item (`createdAt`, `id`). The query uses keyset pagination:

```sql
select id, status, created_at
from orders
where tenant_id = $1 and status = $2
  and (created_at, id) < ($3, $4)
order by created_at desc, id desc
limit $5;
```

Cursors are opaque to clients (base64url JSON, optionally signed to prevent tampering).

## 3. Optimistic concurrency

```http
GET /v1/customers/cus_42
ETag: "v7"
```

```http
PATCH /v1/customers/cus_42
If-Match: "v7"
Content-Type: application/merge-patch+json

{ "displayName": "Asha Rao" }
```

If the stored version is no longer `v7`, respond `412 Precondition Failed` with a problem body; the client re-fetches and retries.

## 4. Long-running operations

```http
POST /v1/reports
{ "type": "MONTHLY_REVENUE", "month": "2026-11" }
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_01JF4

{ "id": "op_01JF4", "status": "RUNNING", "createdAt": "2026-12-11T08:20:00Z" }
```

Clients poll `GET /v1/operations/op_01JF4` (respecting `Retry-After`) or receive a webhook. On completion the operation includes `result` (for example a link to the report) or `error` as a problem object.

## 5. Bulk operations

```http
POST /v1/invoices:batchCreate
{ "requests": [ { ... }, { ... } ] }
```

Response lists results per item with individual status codes and problems, so partial success is explicit:

```json
{ "results": [ { "status": 201, "data": { "id": "inv_1" } }, { "status": 422, "problem": { "code": "VALIDATION_FAILED", "title": "Due date in the past" } } ] }
```

Cap batch sizes (for example 100 items) and document whether the operation is atomic.

## 6. Validation error response

```json
{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Request validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    { "field": "amount.amount", "message": "must be greater than 0" },
    { "field": "dueDate", "message": "must be today or later" }
  ],
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

## 7. Deprecation headers

```http
HTTP/1.1 200 OK
Deprecation: @1767225600
Sunset: Wed, 30 Jun 2027 00:00:00 GMT
Link: <https://api.example.com/docs/migrate-v2>; rel="deprecation"
```

## 8. Rate limiting headers

The RateLimit fields are an IETF draft (draft-ietf-httpapi-ratelimit-headers), not an RFC; the quota syntax below is illustrative and differs between draft versions. `Retry-After` is the standard part.

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
RateLimit-Policy: "default";q=100;w=60
RateLimit: "default";r=0;t=30
```

## 9. Webhook signature verification (receiver side)

```python
import hmac, hashlib, time

def verify(signature_header: str, timestamp: str, body: bytes, secret: bytes) -> bool:
    if abs(time.time() - int(timestamp)) > 300:
        return False
    expected = hmac.new(secret, f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)
```

## 10. OpenAPI snippet conventions

```yaml
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Get an order
      tags: [orders]
      parameters:
        - name: orderId
          in: path
          required: true
          schema: { type: string, pattern: "^ord_[0-9A-Z]{26}$" }
      responses:
        "200":
          description: The order
          content:
            application/json:
              schema: { $ref: "#/components/schemas/Order" }
        "404":
          $ref: "#/components/responses/NotFound"
      security:
        - oauth2: [orders.read]
```

- `operationId` in `camelCase`, unique; every operation tagged; reusable responses and schemas in `components`; examples for request and response bodies; security requirements on every operation.
