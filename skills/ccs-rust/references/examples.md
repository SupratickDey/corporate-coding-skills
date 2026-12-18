# Rust Examples

## 1. Newtype with validation

```rust
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct OrderId(String);

impl TryFrom<String> for OrderId {
    type Error = ValidationError;

    fn try_from(value: String) -> Result<Self, Self::Error> {
        let valid = value.len() == 30
            && value.starts_with("ord_")
            && value[4..].chars().all(|c| c.is_ascii_digit() || c.is_ascii_uppercase());
        if valid { Ok(Self(value)) } else { Err(ValidationError::InvalidOrderId(value)) }
    }
}

impl std::fmt::Display for OrderId {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.0)
    }
}
```

## 2. axum handler with typed errors mapped to responses

```rust
use axum::{extract::{Path, State}, http::StatusCode, response::{IntoResponse, Response}, Json};

#[derive(Debug, thiserror::Error)]
pub enum ApiError {
    #[error(transparent)]
    Refund(#[from] RefundError),
    #[error("invalid input: {0}")]
    Validation(String),
}

impl IntoResponse for ApiError {
    fn into_response(self) -> Response {
        let (status, code) = match &self {
            ApiError::Refund(RefundError::NotFound(_)) => (StatusCode::NOT_FOUND, "ORDER_NOT_FOUND"),
            ApiError::Refund(RefundError::WindowExpired(_)) => (StatusCode::CONFLICT, "REFUND_WINDOW_EXPIRED"),
            ApiError::Validation(_) => (StatusCode::UNPROCESSABLE_ENTITY, "VALIDATION_FAILED"),
            ApiError::Refund(RefundError::Storage(e)) => {
                tracing::error!(error = %e, "storage failure");
                (StatusCode::INTERNAL_SERVER_ERROR, "INTERNAL")
            }
        };
        (status, Json(serde_json::json!({ "status": status.as_u16(), "code": code }))).into_response()
    }
}

#[tracing::instrument(skip(state))]
pub async fn create_refund(
    State(state): State<AppState>,
    principal: Principal,
    Path(order_id): Path<String>,
) -> Result<(StatusCode, Json<Refund>), ApiError> {
    let order_id = OrderId::try_from(order_id).map_err(|e| ApiError::Validation(e.to_string()))?;
    let refund = request_refund(&state.orders, &state.clock, &principal.tenant_id, order_id).await?;
    Ok((StatusCode::CREATED, Json(refund)))
}
```

## 3. Server setup with timeouts and graceful shutdown

```rust
#[tokio::main]
async fn main() -> anyhow::Result<()> {
    tracing_subscriber::fmt().json().with_env_filter(tracing_subscriber::EnvFilter::from_default_env()).init();
    let config = Config::from_env().context("loading configuration")?;
    let pool = sqlx::postgres::PgPoolOptions::new()
        .max_connections(config.db_pool_size)
        .acquire_timeout(std::time::Duration::from_secs(5))
        .connect(&config.database_url)
        .await
        .context("connecting to database")?;

    let app = axum::Router::new()
        .route("/v1/orders/{order_id}/refunds", axum::routing::post(create_refund))
        .layer(tower_http::timeout::TimeoutLayer::with_status_code(axum::http::StatusCode::REQUEST_TIMEOUT, std::time::Duration::from_secs(15)))
        .layer(tower_http::trace::TraceLayer::new_for_http())
        .with_state(AppState::new(pool));

    let listener = tokio::net::TcpListener::bind(("0.0.0.0", config.port)).await?;
    axum::serve(listener, app)
        .with_graceful_shutdown(shutdown_signal())
        .await
        .context("server error")
}

/// Completes on SIGINT (local) or SIGTERM (containers and orchestrators).
async fn shutdown_signal() {
    let ctrl_c = async { let _ = tokio::signal::ctrl_c().await; };
    let terminate = async {
        match tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate()) {
            Ok(mut sig) => { sig.recv().await; }
            Err(e) => tracing::error!(error = %e, "cannot install SIGTERM handler"),
        }
    };
    tokio::select! { _ = ctrl_c => {}, _ = terminate => {} }
}
```

## 4. Bounded concurrency with JoinSet and a semaphore

```rust
pub async fn fetch_rates(client: &RatesClient, currencies: &[String]) -> anyhow::Result<Vec<Rate>> {
    let semaphore = std::sync::Arc::new(tokio::sync::Semaphore::new(8));
    let mut set = tokio::task::JoinSet::new();
    for currency in currencies.iter().cloned() {
        let client = client.clone();
        let permit = semaphore.clone().acquire_owned().await?;
        set.spawn(async move {
            let _permit = permit;
            tokio::time::timeout(std::time::Duration::from_secs(2), client.rate(&currency))
                .await
                .with_context(|| format!("timeout fetching {currency}"))?
        });
    }
    let mut rates = Vec::with_capacity(currencies.len());
    while let Some(joined) = set.join_next().await {
        rates.push(joined??);
    }
    Ok(rates)
}
```

## 5. Tests: unit, property and snapshot

```rust
#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;

    #[test]
    fn rejects_malformed_order_id() {
        assert!(OrderId::try_from("ord_lowercase".to_string()).is_err());
    }

    proptest! {
        #[test]
        fn money_roundtrips_through_minor_units(minor in 0i64..1_000_000_000) {
            let money = Money::from_minor(minor, Currency::Inr);
            prop_assert_eq!(money.to_minor(), minor);
        }
    }

    #[tokio::test]
    async fn refund_after_window_is_rejected() {
        let repo = InMemoryOrders::with(order_placed_days_ago(31));
        let err = request_refund(&repo, &FixedClock::at("2026-12-11T00:00:00Z"), &tenant("t1"), order_id())
            .await
            .unwrap_err();
        assert!(matches!(err, RefundError::WindowExpired(_)));
    }

    #[test]
    fn invoice_rendering_is_stable() {
        insta::assert_snapshot!(render_invoice(&sample_invoice()));
    }
}
```
