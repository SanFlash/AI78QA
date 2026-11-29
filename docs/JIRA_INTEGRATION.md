# Jira and Zephyr integration — Phase 1

## Scope

This first integration slice adds a server-side Jira Cloud REST v3 connector and read-only project discovery. It does not create or update Jira issues yet. Zephyr support is represented as an explicit edition configuration because a Jira installation's app visibility and edition cannot be reliably inferred from the Jira project API alone.

## Configuration

Set these values in the API service environment (never in a `NEXT_PUBLIC_*` variable):

- `JIRA_BASE_URL`: Jira Cloud site URL, for example `https://example.atlassian.net`.
- `JIRA_EMAIL`: Atlassian account email used for API-token authentication.
- `JIRA_API_TOKEN`: Atlassian API token.
- `ZEPHYR_PRODUCT`: optional `scale-cloud`, `scale-dc` or `squad`.

Do not commit real credentials. Use the deployment platform's encrypted secret manager. The API currently has a single-workspace access-key boundary; do not expose it to untrusted users or multiple tenants until proper identity, authorization and tenant isolation are implemented.

## Endpoints

All endpoints are under `/api/v1/integrations/jira`:

- `GET /status`: validates credentials using Jira's `/myself` endpoint. The token is never returned.
- `GET /projects?limit=50`: lists projects visible to the configured account.
- `GET /projects/{project_key}/metadata`: reads project details and issue types, including whether a Bug issue type is available.
- `GET /zephyr/detection`: reports the explicitly configured Zephyr edition. It does not claim automatic detection.

In production, requests must pass the existing API access-key middleware.

## Authentication and transport

Jira Cloud uses HTTP Basic authentication with the Atlassian account email and API token over HTTPS. The connector rejects non-HTTPS base URLs, embedded URL credentials, query strings and fragments. Redirect following is disabled to avoid forwarding credentials to another host. Error responses are sanitized and do not include provider response bodies or secrets.

## Next steps

1. Add encrypted per-workspace integration credential storage and audit events.
2. Add Zephyr-specific authenticated clients and contract tests for the selected edition.
3. Add issue-create metadata discovery and a dry-run payload preview.
4. Implement explicitly approved Jira Bug creation with idempotency keys and evidence links.
5. Add Zephyr test case/result synchronization after the installed edition and API permissions are confirmed.

## Validation

Run API tests with `cd apps/api && python -m pytest tests -q`. Use mocked HTTP responses for connector tests; do not put live credentials in test fixtures.
