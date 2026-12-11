# Kotlin Examples

## 1. Service with value classes, sealed results and an injected clock

```kotlin
@JvmInline value class OrderId(val value: String) {
    init { require(value.matches(Regex("^ord_[0-9A-Z]{26}$"))) { "invalid order id" } }
}

class RefundService(
    private val orders: OrderRepository,
    private val clock: Clock,
) {
    suspend fun request(tenantId: TenantId, orderId: OrderId, reason: RefundReason): RefundResult {
        val order = orders.find(tenantId, orderId) ?: return RefundResult.Rejected(RejectionReason.NOT_FOUND)
        if (Duration.between(order.placedAt, clock.instant()).toDays() > 30) {
            return RefundResult.Rejected(RejectionReason.WINDOW_EXPIRED)
        }
        val refund = order.requestRefund(reason)
        orders.save(order)
        return RefundResult.Approved(refund.id, refund.amount)
    }
}
```

## 2. Parallel decomposition with timeouts and cancellation safety

```kotlin
suspend fun loadDashboard(userId: UserId): Dashboard = coroutineScope {
    val profile = async { profiles.get(userId) }
    val orders = async { orderClient.recent(userId) }
    val rates = async {
        withTimeoutOrNull(2.seconds) { ratesClient.current() } ?: Rates.UNAVAILABLE
    }
    Dashboard(profile.await(), orders.await(), rates.await())
}

suspend fun <T> retrying(times: Int = 3, block: suspend () -> T): T {
    var delayMs = 200L
    repeat(times - 1) {
        try {
            return block()
        } catch (e: CancellationException) {
            throw e // never swallow cancellation
        } catch (e: IOException) {
            delay(delayMs + Random.nextLong(100))
            delayMs *= 2
        }
    }
    return block()
}
```

## 3. Android ViewModel with StateFlow and lifecycle-aware collection

```kotlin
data class OrdersUiState(
    val isLoading: Boolean = false,
    val orders: List<OrderItem> = emptyList(),
    val errorMessage: String? = null,
)

@HiltViewModel
class OrdersViewModel @Inject constructor(
    private val repository: OrdersRepository,
) : ViewModel() {
    private val _state = MutableStateFlow(OrdersUiState())
    val state: StateFlow<OrdersUiState> = _state.asStateFlow()

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true, errorMessage = null) }
            runCatching { repository.recentOrders() }
                .onSuccess { orders -> _state.update { it.copy(isLoading = false, orders = orders) } }
                .onFailure { e ->
                    if (e is CancellationException) throw e
                    _state.update { it.copy(isLoading = false, errorMessage = "Could not load orders") }
                }
        }
    }
}

@Composable
fun OrdersRoute(viewModel: OrdersViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    LaunchedEffect(Unit) { viewModel.load() }
    OrdersScreen(state = state, onRetry = viewModel::load)
}
```

## 4. Ktor route with status pages

```kotlin
fun Application.module(service: RefundService) {
    install(ContentNegotiation) { json() }
    install(StatusPages) {
        exception<IllegalArgumentException> { call, e ->
            call.respond(HttpStatusCode.UnprocessableEntity, Problem("VALIDATION_FAILED", e.message ?: "invalid input"))
        }
    }
    routing {
        authenticate("jwt") {
            post("/v1/orders/{orderId}/refunds") {
                val principal = call.principal<UserPrincipal>()
                    ?: return@post call.respond(HttpStatusCode.Unauthorized)
                val rawOrderId = call.parameters["orderId"]
                    ?: return@post call.respond(HttpStatusCode.BadRequest, Problem("VALIDATION_FAILED", "orderId is required"))
                val request = call.receive<CreateRefundRequest>()
                when (val result = service.request(principal.tenantId, OrderId(rawOrderId), request.reason)) {
                    is RefundResult.Approved -> call.respond(HttpStatusCode.Created, result)
                    is RefundResult.Rejected -> call.respond(HttpStatusCode.Conflict, Problem(result.reason.name, "Refund rejected"))
                }
            }
        }
    }
}
```

`OrderId(rawOrderId)` throws `IllegalArgumentException` for malformed IDs, which the status page maps to 422.

## 5. Tests with runTest, fakes and Turbine

```kotlin
class RefundServiceTest {
    private val clock = Clock.fixed(Instant.parse("2026-12-11T00:00:00Z"), ZoneOffset.UTC)

    @ParameterizedTest
    @CsvSource("0,true", "30,true", "31,false")
    fun `refund window`(daysAgo: Long, allowed: Boolean) = runTest {
        val repo = FakeOrderRepository(TestOrders.placedDaysAgo(daysAgo, clock))
        val result = RefundService(repo, clock).request(TenantId("t1"), TestOrders.ID, RefundReason.LATE)
        assertEquals(allowed, result is RefundResult.Approved)
    }
}

class OrdersViewModelTest {
    @BeforeEach fun setUp() { Dispatchers.setMain(StandardTestDispatcher()) }   // viewModelScope needs Main
    @AfterEach fun tearDown() { Dispatchers.resetMain() }

    @Test
    fun `emits loading then content`() = runTest {
        // The fake suspends briefly (delay(1)) so the loading state is observable.
        val vm = OrdersViewModel(FakeOrdersRepository(listOf(order1), latency = 1.milliseconds))
        vm.state.test {
            assertEquals(OrdersUiState(), awaitItem())
            vm.load()
            assertTrue(awaitItem().isLoading)
            assertEquals(listOf(order1), awaitItem().orders)
        }
    }
}
```
