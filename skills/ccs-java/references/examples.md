# Java Examples

## 1. Spring Boot controller, service and error mapping

```java
@RestController
@RequestMapping("/v1/orders/{orderId}/refunds")
class RefundController {
    private final RefundService refunds;

    RefundController(RefundService refunds) {
        this.refunds = refunds;
    }

    @PostMapping
    ResponseEntity<RefundResponse> create(@PathVariable String orderId,
                                          @Valid @RequestBody CreateRefundRequest request,
                                          @AuthenticationPrincipal Principal principal) {
        Refund refund = refunds.request(principal.tenantId(), orderId, request.reason());
        return ResponseEntity.created(URI.create("/v1/refunds/" + refund.id()))
                .body(RefundResponse.from(refund));
    }
}

record CreateRefundRequest(@NotNull RefundReason reason, @Size(max = 500) String note) {}

@Service
class RefundService {
    private final OrderRepository orders;
    private final Clock clock;

    RefundService(OrderRepository orders, Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    @Transactional
    Refund request(String tenantId, String orderId, RefundReason reason) {
        Order order = orders.findByIdAndTenantId(orderId, tenantId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
        if (Duration.between(order.placedAt(), clock.instant()).toDays() > 30) {
            throw new RefundWindowExpiredException(orderId);
        }
        return order.requestRefund(reason);
    }
}

@RestControllerAdvice
class ProblemHandler {
    @ExceptionHandler(OrderNotFoundException.class)
    ProblemDetail notFound(OrderNotFoundException e) {
        ProblemDetail pd = ProblemDetail.forStatusAndDetail(HttpStatus.NOT_FOUND, "Order not found");
        pd.setProperty("code", "ORDER_NOT_FOUND");
        return pd;
    }

    @ExceptionHandler(RefundWindowExpiredException.class)
    ProblemDetail expired(RefundWindowExpiredException e) {
        ProblemDetail pd = ProblemDetail.forStatusAndDetail(HttpStatus.CONFLICT, "Refund window has expired");
        pd.setProperty("code", "REFUND_WINDOW_EXPIRED");
        return pd;
    }
}
```

## 2. Configuration properties

```java
// Register with @ConfigurationPropertiesScan or @EnableConfigurationProperties(PaymentProperties.class).
// A record with one constructor binds without @ConstructorBinding.
@ConfigurationProperties(prefix = "payments")
@Validated
record PaymentProperties(
        @NotBlank String providerUrl,
        @NotNull @DurationMin(millis = 100) Duration timeout,
        @Min(1) @Max(10) int maxRetries) {}
```

## 3. Virtual threads with fan-out and timeouts (compiled and run on JDK 21)

```java
List<Rate> fetchRates(List<String> currencies) throws InterruptedException {
    try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
        List<Future<Rate>> futures = currencies.stream()
                .map(c -> executor.submit(() -> ratesClient.rate(c)))
                .toList();
        List<Rate> rates = new ArrayList<>(futures.size());
        for (Future<Rate> f : futures) {
            try {
                rates.add(f.get(5, TimeUnit.SECONDS));
            } catch (ExecutionException | TimeoutException e) {
                futures.forEach(x -> x.cancel(true));   // otherwise executor.close() waits for every remaining task
                throw new RatesUnavailableException("rate lookup failed", e);
            }
        }
        return rates;
    }
}
```

## 4. Avoiding N+1 with a DTO projection

```java
// Bad: loads each customer lazily inside the loop
orders.findAll().forEach(o -> print(o.getCustomer().getName()));

// Good: one query returning exactly what the view needs
interface OrderSummaryRepository extends Repository<Order, String> {
    @Query("""
           select new com.example.orders.OrderSummary(o.id, c.name, o.total)
           from Order o join o.customer c
           where o.tenantId = :tenantId and o.placedAt >= :since
           """)
    List<OrderSummary> summaries(@Param("tenantId") String tenantId, @Param("since") Instant since);
}
```

## 5. Tests

```java
@ExtendWith(MockitoExtension.class)
class RefundServiceTest {
    private final Clock clock = Clock.fixed(Instant.parse("2026-12-11T00:00:00Z"), ZoneOffset.UTC);
    private final InMemoryOrderRepository orders = new InMemoryOrderRepository();
    private final RefundService service = new RefundService(orders, clock);

    @ParameterizedTest(name = "order placed {0} days ago allows refund: {1}")
    @CsvSource({"0,true", "30,true", "31,false"})
    void refundWindow(int daysAgo, boolean allowed) {
        orders.save(TestOrders.placedDaysAgo("o1", "t1", daysAgo, clock));
        if (allowed) {
            assertThat(service.request("t1", "o1", RefundReason.LATE).orderId()).isEqualTo("o1");
        } else {
            assertThatThrownBy(() -> service.request("t1", "o1", RefundReason.LATE))
                    .isInstanceOf(RefundWindowExpiredException.class);
        }
    }

    @Test
    void otherTenantCannotRefund() {
        orders.save(TestOrders.placedDaysAgo("o1", "t1", 1, clock));
        assertThatThrownBy(() -> service.request("t2", "o1", RefundReason.LATE))
                .isInstanceOf(OrderNotFoundException.class);
    }
}
```

## 6. ArchUnit layer rule

```java
@AnalyzeClasses(packages = "com.example")
class ArchitectureTest {
    @ArchTest
    static final ArchRule domainIsPure = noClasses().that().resideInAPackage("..domain..")
            .should().dependOnClassesThat().resideInAnyPackage("org.springframework..", "jakarta.persistence..");
}
```
