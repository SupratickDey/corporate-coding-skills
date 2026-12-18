# Kubernetes and containers naming

- Namespaces: `<team>-<env>` or `<app>-<env>`, lowercase.
- Object names: `<app>-<component>` such as `billing-api`, `billing-worker`.
- Labels: `app.kubernetes.io/name`, `app.kubernetes.io/instance`, `app.kubernetes.io/version`, `app.kubernetes.io/component`, `app.kubernetes.io/part-of`, `app.kubernetes.io/managed-by`, plus `team`, `environment`.
- Images: `<registry>/<org>/<app>[-<component>]:<semver>` plus git SHA tag; deploy by digest. Example: `asia-south1-docker.pkg.dev/acme/apps/billing-api:1.4.0`.
- Helm charts: chart name equals app name; values keys `camelCase`.
