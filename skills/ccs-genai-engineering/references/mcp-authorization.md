# MCP authorization duties (spec revision 2026-07-28)

Source: modelcontextprotocol.io/specification/2026-07-28/basic/authorization. Re-check the current revision before relying on this list.

## MCP server (OAuth 2.1 resource server)

- Serve OAuth 2.0 Protected Resource Metadata (RFC 9728) and point clients to the authorization server.
- Validate every access token and accept only tokens issued for this server (audience check, RFC 8707).
- Never accept or pass through tokens meant for another resource; call downstream APIs with their own credentials.
- Return 401 for missing or invalid tokens and 403 with `error="insufficient_scope"` and the needed `scope` for insufficient permissions; do not widen access.
- Include the scopes needed for one operation in a single challenge; keep scopes minimal.
- Map the authenticated user to per-user tool and data permissions on every call.

## MCP client

- Use OAuth 2.1 with PKCE; record the expected issuer and validate the `iss` response parameter before exchanging the code.
- Send the `resource` parameter (canonical server URI) in both authorization and token requests.
- Send `Authorization: Bearer` on every request; never put tokens in the query string; never send tokens issued by another authorization server.
- Keep refresh tokens confidential; retry step-up authorization only a few times.

## Transport

- stdio servers read credentials from the environment, not from the protocol.
