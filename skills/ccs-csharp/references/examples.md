# C# Examples

## 1. Minimal API endpoint group with validation and problem details

```csharp
var builder = WebApplication.CreateBuilder(args);
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer();
builder.Services.AddAuthorization();
builder.Services.AddValidation();   // .NET 10+; on .NET 8/9 use an endpoint filter or FluentValidation
builder.Services.AddProblemDetails();
builder.Services.AddExceptionHandler<DomainExceptionHandler>();
builder.Services.AddScoped<RefundService>();
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddOptions<PaymentOptions>()
    .BindConfiguration("Payment")
    .ValidateDataAnnotations()
    .ValidateOnStart();

var app = builder.Build();
app.UseExceptionHandler();

var refunds = app.MapGroup("/v1/orders/{orderId}/refunds").RequireAuthorization();
refunds.MapPost("/", async (string orderId, CreateRefundRequest request, RefundService service,
                            ClaimsPrincipal user, CancellationToken ct) =>
{
    var refund = await service.RequestAsync(user.TenantId(), orderId, request.Reason, ct);
    return TypedResults.Created($"/v1/refunds/{refund.Id}", RefundResponse.From(refund));
});

app.Run();

public sealed record CreateRefundRequest(RefundReason Reason, [property: MaxLength(500)] string? Note);

public sealed class PaymentOptions
{
    [Required, Url] public required string ProviderUrl { get; init; }
    [Range(1, 10)] public int MaxRetries { get; init; } = 3;
}
```

## 2. Domain exception handler

```csharp
internal sealed class DomainExceptionHandler(IProblemDetailsService problems) : IExceptionHandler
{
    public async ValueTask<bool> TryHandleAsync(HttpContext ctx, Exception ex, CancellationToken ct)
    {
        (int status, string code, string title)? mapped = ex switch
        {
            OrderNotFoundException => (404, "ORDER_NOT_FOUND", "Order not found"),
            RefundWindowExpiredException => (409, "REFUND_WINDOW_EXPIRED", "Refund window has expired"),
            _ => null
        };
        if (mapped is null) return false;

        ctx.Response.StatusCode = mapped.Value.status;
        return await problems.TryWriteAsync(new ProblemDetailsContext
        {
            HttpContext = ctx,
            ProblemDetails = { Status = mapped.Value.status, Title = mapped.Value.title, Extensions = { ["code"] = mapped.Value.code } }
        });
    }
}
```

## 3. Service with EF Core projection and cancellation

```csharp
public sealed class RefundService(BillingDbContext db, TimeProvider time)
{
    public async Task<Refund> RequestAsync(string tenantId, string orderId, RefundReason reason, CancellationToken ct)
    {
        var order = await db.Orders
            .Where(o => o.Id == orderId && o.TenantId == tenantId)
            .SingleOrDefaultAsync(ct)
            ?? throw new OrderNotFoundException(orderId);

        if (time.GetUtcNow() - order.PlacedAt > TimeSpan.FromDays(30))
            throw new RefundWindowExpiredException(orderId);

        var refund = order.RequestRefund(reason);
        await db.SaveChangesAsync(ct);
        return refund;
    }

    public Task<List<OrderSummary>> RecentAsync(string tenantId, CancellationToken ct) =>
        db.Orders.AsNoTracking()
            .Where(o => o.TenantId == tenantId)
            .OrderByDescending(o => o.PlacedAt)
            .Take(50)
            .Select(o => new OrderSummary(o.Id, o.Customer.Name, o.Total))
            .ToListAsync(ct);
}
```

## 4. Typed HttpClient with resilience

```csharp
builder.Services.AddHttpClient<RatesClient>(c =>
{
    c.BaseAddress = new Uri(builder.Configuration["Rates:BaseUrl"]!);
})
.AddStandardResilienceHandler(o =>
{
    o.Retry.DisableForUnsafeHttpMethods();   // this client only reads; remove if POST is sent with idempotency keys
    o.AttemptTimeout.Timeout = TimeSpan.FromSeconds(2);
    o.TotalRequestTimeout.Timeout = TimeSpan.FromSeconds(10);
    o.Retry.MaxRetryAttempts = 3;
});
```

## 5. Logging with source generators

```csharp
internal static partial class Log
{
    [LoggerMessage(EventId = 1001, Level = LogLevel.Information, Message = "Refund {RefundId} requested for order {OrderId}")]
    public static partial void RefundRequested(ILogger logger, string refundId, string orderId);
}
```

## 6. xUnit tests with FakeTimeProvider and WebApplicationFactory

```csharp
public class RefundServiceTests
{
    [Theory]
    [InlineData(0, true)]
    [InlineData(30, true)]
    [InlineData(31, false)]
    public async Task RefundWindow(int daysAgo, bool allowed)
    {
        var time = new FakeTimeProvider(DateTimeOffset.Parse("2026-12-11T00:00:00Z"));
        await using var db = TestDb.Create();
        db.Orders.Add(TestOrders.PlacedDaysAgo("o1", "t1", daysAgo, time));
        await db.SaveChangesAsync();
        var service = new RefundService(db, time);

        var act = () => service.RequestAsync("t1", "o1", RefundReason.Late, CancellationToken.None);

        if (allowed) await act.Should().NotThrowAsync();
        else await act.Should().ThrowAsync<RefundWindowExpiredException>();
    }
}

public class RefundApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task Unauthenticated_request_is_rejected()
    {
        var client = factory.CreateClient();
        var response = await client.PostAsJsonAsync("/v1/orders/o1/refunds", new { reason = "Late" });
        response.StatusCode.Should().Be(HttpStatusCode.Unauthorized);
    }
}
```
