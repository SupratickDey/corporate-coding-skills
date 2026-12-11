# C++ Examples

## 1. RAII wrapper for a C resource

```cpp
#include <cstdio>
#include <memory>
#include <stdexcept>
#include <string>

struct FileCloser {
    void operator()(std::FILE* f) const noexcept { if (f) std::fclose(f); }
};
using FilePtr = std::unique_ptr<std::FILE, FileCloser>;

[[nodiscard]] FilePtr open_file(const std::string& path, const char* mode) {
    FilePtr f{std::fopen(path.c_str(), mode)};
    if (!f) throw std::runtime_error("cannot open " + path);
    return f;   // closed automatically on every path
}
```

## 2. Value type with invariants and std::expected

```cpp
#include <cstdint>
#include <expected>
#include <string>
#include <string_view>

enum class MoneyError { negative_amount, invalid_currency };

class Money {
public:
    [[nodiscard]] static std::expected<Money, MoneyError> create(std::int64_t minor, std::string_view currency) {
        if (minor < 0) return std::unexpected(MoneyError::negative_amount);
        if (currency.size() != 3) return std::unexpected(MoneyError::invalid_currency);
        return Money{minor, std::string{currency}};
    }
    [[nodiscard]] std::int64_t minor() const noexcept { return minor_; }
    [[nodiscard]] const std::string& currency() const noexcept { return currency_; }
    friend bool operator==(const Money&, const Money&) = default;

private:
    Money(std::int64_t minor, std::string currency) : minor_{minor}, currency_{std::move(currency)} {}
    std::int64_t minor_;
    std::string currency_;
};
```

## 3. Interface, ownership and dependency injection

```cpp
class OrderRepository {
public:
    virtual ~OrderRepository() = default;
    [[nodiscard]] virtual std::optional<Order> find(const TenantId&, const OrderId&) const = 0;
    virtual void save(const Order&) = 0;
};

class RefundService final {
public:
    RefundService(OrderRepository& orders, std::function<std::chrono::sys_seconds()> now)
        : orders_{orders}, now_{std::move(now)} {}

    [[nodiscard]] std::expected<Refund, RefundError> request(const TenantId& tenant, const OrderId& id) {
        auto order = orders_.find(tenant, id);
        if (!order) return std::unexpected(RefundError::not_found);
        if (now_() - order->placed_at() > std::chrono::days{30}) return std::unexpected(RefundError::window_expired);
        Refund refund = order->request_refund();
        orders_.save(*order);
        return refund;
    }

private:
    OrderRepository& orders_;                                  // non-owning; caller guarantees lifetime
    std::function<std::chrono::sys_seconds()> now_;
};
```

## 4. Thread-safe cache with cooperative cancellation

```cpp
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <optional>
#include <shared_mutex>
#include <string>
#include <stop_token>
#include <thread>
#include <unordered_map>

class RateCache {
public:
    std::optional<double> get(const std::string& currency) const {
        std::shared_lock lock{mutex_};
        auto it = rates_.find(currency);
        return it == rates_.end() ? std::nullopt : std::optional{it->second};
    }
    void put(std::string currency, double rate) {
        std::unique_lock lock{mutex_};
        rates_.insert_or_assign(std::move(currency), rate);
    }

private:
    mutable std::shared_mutex mutex_;
    std::unordered_map<std::string, double> rates_;
};

class RateRefresher {
public:
    RateRefresher(RateCache& cache, RatesClient& client)
        : cache_{cache}, client_{client}, worker_{[this](std::stop_token stop) { run(stop); }} {}
    // std::jthread requests stop and joins in its destructor, so the thread never outlives its owner.

private:
    void run(std::stop_token stop) {
        while (!stop.stop_requested()) {
            try {   // an exception escaping a thread calls std::terminate
                for (auto& [currency, rate] : client_.fetch_all()) cache_.put(currency, rate);
            } catch (const std::exception& e) {
                log_error("rate refresh failed", e.what());
            }
            std::unique_lock lock{mutex_};
            wakeup_.wait_for(lock, stop, std::chrono::seconds{30}, [] { return false; });  // wakes early on stop
        }
    }

    RateCache& cache_;
    RatesClient& client_;
    std::mutex mutex_;
    std::condition_variable_any wakeup_;
    std::jthread worker_;   // declared last: starts after the members it uses are initialised
};
```

## 5. Common bugs and fixes

| Bug | Fix |
| --- | --- |
| `std::string_view sv = make_string();` (dangling) | Keep the `std::string` alive or store a `std::string` |
| Erasing from a vector while iterating with a range-for | `std::erase_if(v, pred)` |
| `for (auto x : big_vector_of_objects)` copies each element | `for (const auto& x : ...)` |
| Missing virtual destructor in a polymorphic base | `virtual ~Base() = default;` |
| `new` in a constructor argument list leaking on exception | `std::make_unique` |
| Signed/unsigned comparison in loops | Use `std::size_t` or `std::ssize()` |

## 6. GoogleTest

```cpp
TEST(RefundServiceTest, RejectsAfterThirtyDays) {
    FakeOrderRepository repo;
    repo.add(order_placed_days_ago(31));
    RefundService service{repo, fixed_clock("2026-12-11T00:00:00Z")};

    auto result = service.request(TenantId{"t1"}, OrderId{"o1"});

    ASSERT_FALSE(result.has_value());
    EXPECT_EQ(result.error(), RefundError::window_expired);
}
```
