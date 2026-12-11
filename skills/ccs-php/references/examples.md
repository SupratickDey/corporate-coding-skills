# PHP Examples

## 1. Laravel: Form Request, Policy, thin controller, service

```php
<?php

declare(strict_types=1);

namespace App\Http\Requests;

use App\Billing\RefundReason;
use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Validation\Rules\Enum;

final class CreateRefundRequest extends FormRequest
{
    public function authorize(): bool
    {
        return $this->user()->can('refund', $this->route('order'));
    }

    /** @return array<string, mixed> */
    public function rules(): array
    {
        return [
            'reason' => ['required', new Enum(RefundReason::class)],
            'note' => ['nullable', 'string', 'max:500'],
        ];
    }
}
```

```php
<?php

declare(strict_types=1);

namespace App\Http\Controllers;

use App\Billing\RefundReason;
use App\Billing\RefundService;
use App\Http\Requests\CreateRefundRequest;
use App\Http\Resources\RefundResource;
use App\Models\Order;
use Illuminate\Http\JsonResponse;

final class RefundController
{
    public function __construct(private readonly RefundService $refunds) {}

    public function store(CreateRefundRequest $request, Order $order): JsonResponse
    {
        $refund = $this->refunds->request($order, $request->enum('reason', RefundReason::class));

        return (new RefundResource($refund))->response()->setStatusCode(201);
    }
}
```

```php
<?php

declare(strict_types=1);

namespace App\Billing;

use App\Models\Order;
use App\Models\Refund;
use Illuminate\Support\Facades\DB;
use Psr\Clock\ClockInterface;

final readonly class RefundService
{
    public function __construct(private ClockInterface $clock) {}

    public function request(Order $order, RefundReason $reason): Refund
    {
        if ($order->placed_at->diffInDays($this->clock->now()) > 30) {
            throw new RefundWindowExpired($order->id);
        }

        return DB::transaction(function () use ($order, $reason): Refund {
            $payment = $order->payments()->captured()->lockForUpdate()->firstOrFail();

            return $payment->refunds()->create([
                'amount_minor' => $payment->refundableAmountMinor(),
                'reason' => $reason,
                'status' => RefundStatus::Pending,
            ]);
        });
    }
}
```

Route model binding must be tenant-scoped (a global scope on `Order` filtering by the authenticated tenant, or `scopeBindings()`), so `Order $order` can never resolve another tenant's order.

## 2. Plain PDO with prepared statements

```php
$pdo = new PDO($dsn, $user, $password, [
    PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
    PDO::ATTR_EMULATE_PREPARES => false,
    PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
]);

$stmt = $pdo->prepare('SELECT id, status, total_minor FROM orders WHERE tenant_id = :tenant AND id = :id');
$stmt->execute(['tenant' => $tenantId, 'id' => $orderId]);
$order = $stmt->fetch() ?: throw new OrderNotFound($orderId);
```

## 3. Symfony: DTO validation and voter

```php
final class CreateRefundInput
{
    public function __construct(
        #[Assert\NotNull] public readonly ?RefundReason $reason = null,
        #[Assert\Length(max: 500)] public readonly ?string $note = null,
    ) {}
}

#[Route('/v1/orders/{id}/refunds', methods: ['POST'])]
public function create(Order $order, #[MapRequestPayload] CreateRefundInput $input): JsonResponse
{
    $this->denyAccessUnlessGranted(OrderVoter::REFUND, $order);
    $refund = $this->refunds->request($order, $input->reason);

    return $this->json(RefundView::from($refund), 201);
}
```

## 4. Pest tests

```php
it('rejects refunds after 30 days', function () {
    $clock = new FrozenClock(new DateTimeImmutable('2026-12-11T00:00:00Z'));
    $order = Order::factory()->placedDaysAgo(31, $clock)->create();

    expect(fn () => (new RefundService($clock))->request($order, RefundReason::Late))
        ->toThrow(RefundWindowExpired::class);
});

it('forbids refunding another tenant order', function () {
    $order = Order::factory()->forTenant(Tenant::factory())->create();
    actingAs(User::factory()->create());

    postJson("/v1/orders/{$order->id}/refunds", ['reason' => 'late'])->assertNotFound();
});
```
