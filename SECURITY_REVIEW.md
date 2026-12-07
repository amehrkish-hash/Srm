# Security and code review — delivery branch

## Changes applied

- Added employee accounts with salted PBKDF2-HMAC-SHA256 password hashes and constant-time comparisons.
- Added roles: admin, purchasing, warehouse and viewer; restricted dashboard pages and administrative operations by role.
- Added session idle timeout and logout. The Streamlit session owns its agent; no mutable agent is globally cached.
- Added audit events and persistent failed-login throttling (five failures in 15 minutes per username).
- Made demo data seeding non-destructive.
- Anchored SQLite paths to the project root and added rollback/cleanup to the database context manager.
- Corrected inventory filters to apply before SQL limits and corrected handling of zero/missing consumption.
- Grouped financial totals by currency instead of adding unlike currencies.
- Made reorder-point calculation read-only in LLM tools; removed bulk write action from the LLM tool list. The dashboard exposes bulk recalculation to admins only.
- Preserved LangGraph tool messages in the agent conversation state.
- Added an offline, deterministic demo mode that clearly labels itself as sample-data mode.

## Remaining deployment controls

This application uses server-side Streamlit session state for local application login. It does not issue JWTs or expose a bearer-token API. For public/enterprise deployment, place it behind HTTPS and a hardened reverse proxy, add network/IP rate limiting, configure secure cookie and header policy, use a managed secrets store and backups, and prefer organization SSO/OIDC when available. Run multi-user concurrency tests against the selected production database before acceptance.

## Data and business acceptance

The seed supplier and inventory data are fictional demonstration values. The reorder-point and suggested-quantity formulas are examples; company-specific consumption windows, lead-time distributions, minimum order quantities, packaging multiples, supplier constraints, currency conversion and procurement approval workflow require sign-off from the business owner before operational use.

## Test commands

```bash
python -m compileall -q app main.py demo_cli.py
pytest -q
python demo_cli.py
```
