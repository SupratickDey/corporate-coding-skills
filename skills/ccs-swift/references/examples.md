# Swift Examples

## 1. API client with async/await, typed errors and Codable

```swift
import Foundation

enum APIError: Error, Equatable {
    case invalidResponse
    case http(status: Int, code: String?)
    case decoding
    case transport
}

struct Problem: Decodable { let code: String? }

protocol OrdersAPI: Sendable {
    func recentOrders() async throws(APIError) -> [Order]
}

struct HTTPOrdersAPI: OrdersAPI {
    let baseURL: URL
    let session: URLSession
    let tokenProvider: @Sendable () async throws -> String

    func recentOrders() async throws(APIError) -> [Order] {
        var request = URLRequest(url: baseURL.appending(path: "v1/orders"))
        request.timeoutInterval = 15
        do {
            request.setValue("Bearer \(try await tokenProvider())", forHTTPHeaderField: "Authorization")
            let (data, response) = try await session.data(for: request)
            guard let http = response as? HTTPURLResponse else { throw APIError.invalidResponse }
            guard (200..<300).contains(http.statusCode) else {
                throw APIError.http(status: http.statusCode, code: try? JSONDecoder().decode(Problem.self, from: data).code)
            }
            do {
                return try JSONDecoder.api.decode(Page<Order>.self, from: data).data
            } catch {
                throw APIError.decoding
            }
        } catch let error as APIError {
            throw error
        } catch {
            throw APIError.transport
        }
    }
}

extension JSONDecoder {
    static let api: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return decoder
    }()
}
```

## 2. Keychain storage for tokens

```swift
import Security

enum KeychainError: Error { case unexpectedStatus(OSStatus) }

struct TokenStore {
    let service = "com.example.app.auth"

    func save(_ token: String, account: String) throws {
        let data = Data(token.utf8)
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
        ]
        SecItemDelete(query as CFDictionary)
        var attributes = query
        attributes[kSecValueData as String] = data
        attributes[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        let status = SecItemAdd(attributes as CFDictionary, nil)
        guard status == errSecSuccess else { throw KeychainError.unexpectedStatus(status) }
    }
}
```

## 3. SwiftUI view driven by an observable view model

```swift
import SwiftUI

enum LoadState<Value> {
    case idle, loading, loaded(Value), failed(Error)
}

struct OrdersView: View {
    @State private var viewModel: OrdersViewModel

    init(viewModel: OrdersViewModel) { _viewModel = State(initialValue: viewModel) }

    var body: some View {
        content
            .navigationTitle("Orders")
            .task { await viewModel.load() }          // cancelled automatically when the view disappears
            .refreshable { await viewModel.load() }
    }

    @ViewBuilder private var content: some View {
        switch viewModel.state {
        case .idle, .loading:
            ProgressView("Loading orders")
        case .loaded(let orders) where orders.isEmpty:
            ContentUnavailableView("No orders yet", systemImage: "shippingbox")
        case .loaded(let orders):
            List(orders) { order in
                OrderRow(order: order)
                    .accessibilityElement(children: .combine)
            }
        case .failed:
            ContentUnavailableView {
                Label("Could not load orders", systemImage: "exclamationmark.triangle")
            } actions: {
                Button("Try again") { Task { await viewModel.load() } }
            }
        }
    }
}
```

## 4. Actor protecting shared mutable state

```swift
actor RateCache {
    private var rates: [String: Decimal] = [:]
    private var inFlight: [String: Task<Decimal, Error>] = [:]

    func rate(for currency: String, fetch: @Sendable @escaping () async throws -> Decimal) async throws -> Decimal {
        if let cached = rates[currency] { return cached }
        if let task = inFlight[currency] { return try await task.value }   // coalesce concurrent requests
        let task = Task { try await fetch() }
        inFlight[currency] = task
        defer { inFlight[currency] = nil }
        let value = try await task.value
        rates[currency] = value
        return value
    }
}
```

## 5. Swift Testing

```swift
import Testing

@MainActor
struct OrdersViewModelTests {
    @Test("shows orders after a successful load")
    func loadsOrders() async {
        let viewModel = OrdersViewModel(repository: FakeOrdersRepository(result: .success([.sample])))
        await viewModel.load()
        guard case .loaded(let orders) = viewModel.state else {
            Issue.record("expected loaded state")
            return
        }
        #expect(orders == [.sample])
    }

    @Test("refund window", arguments: [(0, true), (30, true), (31, false)])
    func refundWindow(daysAgo: Int, allowed: Bool) {
        let order = Order.sample(placedDaysAgo: daysAgo, now: .fixed)
        #expect(RefundPolicy(now: .fixed).allows(order) == allowed)
    }
}
```
