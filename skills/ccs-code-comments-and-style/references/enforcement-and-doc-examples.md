# Enforcement configs and doc comment examples

## Enforcement

Copy `scripts/check_text_style.py` from this skill into the repository (for example `tools/check_text_style.py`) and wire it in:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: text-style
        name: no em dashes, emojis, arrows or smart quotes
        entry: python3 tools/check_text_style.py
        language: system
        types: [text]
```

```yaml
# CI step (any CI system)
- name: Text style
  run: git ls-files -z | xargs -0 python3 tools/check_text_style.py
```

Commit messages are checked with a `commit-msg` hook:

```yaml
  - repo: local
    hooks:
      - id: commit-message-style
        name: commit message text style
        entry: python3 tools/check_text_style.py
        language: system
        stages: [commit-msg]
```

Allow-list legitimate files with `--allow 'locales/**' --allow 'tests/fixtures/unicode/**'`. Never allow-list source directories wholesale.


## Doc comment examples

```go
// Refund requests a refund for an order owned by tenantID.
//
// It returns ErrNotFound if the order does not exist for the tenant and
// ErrRefundWindowExpired if the order was placed more than 30 days ago.
// Refund is safe for concurrent use; concurrent calls for the same order
// are serialised by a row lock on the payment.
func (s *Service) Refund(ctx context.Context, tenantID, orderID string) (Refund, error)
```

```typescript
/**
 * Calculates the prorated charge for a mid-cycle plan change.
 *
 * @param change - Old and new plan prices in minor units, and the change date.
 * @returns The amount to charge now, in minor units. Never negative.
 * @throws {InvalidPlanChangeError} If the change date is outside the current billing period.
 */
export function prorate(change: PlanChange): number { ... }
```

