# Agent instructions

Read `README.md` before making changes. This template contains a FastAPI API (`backend/app`), PostgreSQL migrations (`backend/migrations`), S3 adapter, Vue/Vite/Bun frontend (`frontend`), Astrict deployment manifest (`astrict.yaml`), and application permissions (`access.yaml`).

- **Before you write or change any UI, run `astrict design` and follow it**, including its screenshot review. It covers the organization's brand, choosing a look and the page to read for your case. If the command is unknown, use `npx --yes @astrict/cli@latest design`.
- `frontend/src/App.vue` is an example page: replace it. The look lives in `frontend/src/tokens.css`; brand colors go in `frontend/src/brand.css` with `astrict brand tokens --out src/brand.css`. Use the tokens (`bg-primary`, `text-muted-foreground`, `text-link`) and the components in `frontend/src/components`, never hex values in components.
- Keep domain rules, service operations, API routes and infrastructure adapters separate.
- Trust Astrict identity headers only behind its private gateway. Enforce permissions and record ownership server-side. Preserve same-origin checks on state-changing browser requests.
- Membership administration additionally requires an internal Astrict user with the relevant platform authority. Keep the backend workload adapter, retry keys, and `MemberManagement` capability checks when adapting the People flow. A pending invitation is not an active user or a business-project link. Assign app roles separately after membership is active.
- The frontend is private and requires sign-in. Always place the signed-in user's avatar in a logical, visible location, such as an app header or account menu. `AppHeader` already shows it. Otherwise use `useCurrentUser()` and `UserAvatar`; keep a graceful fallback when profile details are unavailable.
- Put webhook senders in `app/services/webhooks.py` and event handlers in `app/services/event_handlers.py`. Always verify the signature. Never add private routes to `app/webhooks.py`: it is public. Handlers must be safe to run twice; emit events in the same transaction as the change they describe.
- Never put secrets in frontend code, Vite variables, logs, Git, or Docker build arguments. Keep images environment-neutral.
- Every process calls `errors.configure()` (`app/infrastructure/errors.py`) first; use `hide_messages=True` where it handles data from outside. Log with `logger.error` only what someone must look at: it becomes an error in the Logs tab. Never put customer data in exception or log messages.
- Use additive, rollback-compatible database migrations. Never edit an applied migration.
- Run `python -m pytest` in `backend`, `bun run build` in `frontend`, and `astrict validate --offline` at the root. Run connected tests against a dedicated Development project when possible.
