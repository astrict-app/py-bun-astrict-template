# Python + Vue on Astrict

A full-stack starting point for an Astrict project: FastAPI, PostgreSQL, S3-compatible object storage, Vue, Vite, Tailwind CSS, Bun, and shadcn-vue. Astrict handles sign-in at its gateway; the API checks application permissions with the workload API.

## Start a project

1. Create an Astrict project and clone its empty repository. See the [Astrict Git guide](https://docs.astrict.dev/git/).
2. Copy the contents of this template into the project checkout **without its `.git` directory**. Keep the project's Git remote and `.astrict/project.json` if present.
3. In `astrict.yaml`, replace every occurrence of `replace-this-name.astrict.app` with the same available app hostname. In the project's **Storage → Credentials**, copy the SQL and object-storage credential folder paths into the API service's `secrets` list, and the SQL path into those of `webhooks` and `events-retry`. Delete these two services if you do not need events. Use Development values when running locally.
4. Sign in with `astrict --target prod login`, link the project if necessary with `astrict --target prod link --project <project>`, then run:

   ```sh
   astrict --target prod validate --offline
   astrict --target prod up
   ```

Open the local URL printed by the CLI. The API health endpoint is `/api/health` and OpenAPI is at `/api/docs`. Connected `astrict up` uses your CLI identity, Development storage and a temporary workload token. `astrict up --offline` runs without storage or workload authorization; the placeholder identity is not a signed-in user.

## Access and users

The `web` and `api` routes in `astrict.yaml` are private; only `/hooks` is public, and it runs a separate app (`app.webhooks`) without the API's routes. The backend trusts `X-Astrict-*` headers only because the Astrict gateway strips client-supplied values and injects verified identity. **Do not expose the API directly to untrusted clients.** If you run Uvicorn directly, the headers can be forged; use that only for isolated development.

`GET /api/me` returns the signed-in user's verified `user_id`, display `name`, and Astrict avatar values. The server finds the caller in the project's workload member directory; it never exposes the workload token or other members. The response has `Cache-Control: no-store`. `profile_status` is `available` when the member profile was found, `not_found` when the caller has no explicit project-member record, and `unavailable` when the directory cannot be reached or the bounded lookup cannot finish. In the latter two cases, the verified user ID is still returned and the profile fields are null. The lookup uses at most 20 pages of 100 members and a five-second total timeout; very large projects should replace it with a direct profile API if one becomes available. It does not return email because the workload directory does not supply it.

In Vue, call `getCurrentUser()` from `src/lib/current-user.ts`, or use `useCurrentUser()` to load and refresh it from a component. `UserAvatar.vue` renders Astrict's generated avatar from the returned subject and ink, falling back to a generic icon if profile details are unavailable. `AppHeader.vue` shows it, with room for a logo and navigation. Keep an avatar in a logical place in your app: its frontend requires Astrict sign-in.

`access.yaml` defines `app.users.manage`, an admin role, and an assignable member role. On deployment Astrict activates this catalog. To test it in Development, publish the catalog as described in [app permissions](https://docs.astrict.dev/access/app-permissions), and assign the admin role to your test user. `POST /api/users/roles` assigns a permitted role to an **existing project member**, with an acting-user assertion. It does not invite users or grant project entry. Missing identity, permission, assertion, or an unavailable authorization service fails closed. The API rejects cross-origin browser writes; keep state-changing endpoints behind that check.

### Add and invite people

The starter's **People** component adds existing colleagues and external guests, sends activation invitations to new accounts, and lists and cancels pending invitations. It requires the delegated membership routes in Astrict's workload API. The browser calls only this app's `/api/users/` backend; workload credentials and user assertions remain on the server.

Both permission layers must allow the action: the app backend requires `app.users.manage`, and Astrict requires an active **internal organization member** with `project.manage` for project membership. An external application administrator cannot invite people. The organization invitation option additionally requires `org.members.add` and authority to delegate baseline Organization Member membership. An app administrator role does not grant these Astrict permissions; assign them separately in the Console.

An existing Astrict account is added immediately to the app and receives no activation email. A new account remains pending until acceptance. Project invitations grant baseline app entry without organization membership or application roles. Organization invitations grant only internal organization membership after acceptance; add the person to the app separately afterwards. Acceptance rechecks the inviter's current authority and internal membership.

Reuse `backend/app/services/membership.py`, the routes in `backend/app/api/routes.py`, `frontend/src/lib/membership.ts`, and `MemberManagement.vue`. The component emits `completed` with `added`, `already_member`, or `invited`. For your own business-project links, use `user_id` only for active membership; retain `invitation_id` for pending recipients. Application roles are assigned separately through the existing role route after membership is active.

The frontend creates one `Idempotency-Key` per submission and retains it after an ambiguous failure. Repeating that request replays the original result without sending a second invitation. Changing the recipient or membership type creates a new key. Capability flags control the interface; Astrict rechecks authority for every actual operation. Offline runs cannot send invitations. Connected Development can use a workload credential bound to the CLI user's live session.

Project membership is shared across the project's environments: an authorized action in Development or staging also changes entry to the production app. Test with a dedicated project. Pending organization invitations are restricted to the originating app project and environment; project invitations are project-wide. See [members and invitations](https://docs.astrict.dev/access/invitations) for the API contract and verification steps.

## Develop

Python 3.12 and Bun 1.3.4 are used by the template. In `backend/`, create a Python environment and install `requirements-dev.txt`, then run `python -m pytest`. The event tests need a throwaway PostgreSQL in `TEST_DATABASE_URL`, whose `events` table they empty, and are skipped without it. To run the API outside the gateway, use `uvicorn app.main:app --reload` only in an isolated environment. In `frontend/`, run `bun install --frozen-lockfile`, `bun run dev`, and `bun run build`. Add shadcn-vue components with `bunx --bun shadcn-vue@latest add <component>`.

The frontend uses relative `/api/` URLs and same-origin cookies. Its Vite dev proxy targets `localhost:8000`; direct development requests do not provide a verified Astrict identity. Vite `VITE_*` settings are public build-time values: never put credentials there. Use service runtime secrets for the backend instead. The static build uses a pinned Bun version via npm because Astrict's static builder supplies Node.

### Design

Run `astrict design` before you build a page: it is a short guide that starts from your organization's brand. `frontend/src/App.vue` is only an example.

- `src/tokens.css` holds the look: colors, type, corners and easing. Components take everything from it.
- `src/brand.css` overrides the colors with your organization's. Fill it with `astrict brand tokens --out src/brand.css`, run in `frontend/`, and get logos and the favicon with `astrict brand pull`.
- `src/components/ui` has Button, Input, Label, Badge, Table, Dialog and Skeleton. `StateMessage` is for empty and failed states and `AppHeader` for the page header. They cover keyboard focus, phone sizes and reduced motion.
- Install fonts with the app, for example `bun add @fontsource-variable/<name>`, and name them in `tokens.css`.

## Webhooks and events

A webhook is a request to `/hooks/<source>`. The `webhooks` service checks its signature, stores it in the `events` table, answers `202` and then runs the handler. Repeated deliveries with the same ID are stored once.

| Source | URL | Secret |
| --- | --- | --- |
| GitHub (content type `application/json`) | `/hooks/github` | `WEBHOOK_SECRET_GITHUB` |
| Stripe | `/hooks/stripe` | `WEBHOOK_SECRET_STRIPE` |
| [Standard Webhooks](https://www.standardwebhooks.com), such as your own systems | `/hooks/standard` | `WEBHOOK_SECRET_STANDARD` (base64) |

Store the secrets in an Astrict folder and import it in the `webhooks` service. A source without a secret answers `503`. Add other senders in `app/services/webhooks.py`.

Handle an event in `app/services/event_handlers.py`. The type is the source plus the sender's own type:

```python
@on("stripe.invoice.paid")
def invoice_paid(event):
    with event.transaction() as db:  # Commits your change and "done" together.
        db.execute("UPDATE orders SET paid = true WHERE invoice_id = %s", (event.payload["data"]["object"]["id"],))
```

Emit your own events in the same transaction as the change they describe, then process them after the response (`background` is FastAPI's `BackgroundTasks`):

```python
with session() as db:
    db.execute("INSERT INTO orders ...")
    emit(db, "order.created", {"order_id": order_id})
background.add_task(process_soon)
```

- **Handlers can run more than once and in any order.** Make them repeatable, and use `event.id` as the idempotency key for other APIs. A handler must finish within 10 minutes. Make slow calls before opening `event.transaction()`.
- A handler that raises is retried up to 8 times over about 2 hours; the `events-retry` cron job runs due retries every 5 minutes. After that the event stays `failed` with its `last_error`. Run it again with `UPDATE events SET status = 'pending', attempts = 0, available_at = now(), finished_at = NULL WHERE id = ...`.
- Each container processes its own events one at a time. For steady or slow work, enable the `events-worker` service in `astrict.yaml`. It is always on.
- Payloads are stored in PostgreSQL and deleted 30 days after they are done.
- A sleeping service holds the webhook while it starts. Set `scale_to_zero: false` on `webhooks` for a sender that gives up within a few seconds or never retries.

## Storage and logs

`app.infrastructure.database.session()` opens a transaction-scoped connection using `DATABASE_POOLED_URL` or `DATABASE_URL`. SQL migrations in `backend/migrations/` run on startup through the direct `DATABASE_URL` under an advisory lock. Add new numbered files; never edit an applied migration and keep new schemas compatible with the previous release.

`app.infrastructure.storage` uses `S3_ENDPOINT`, `S3_REGION`, `S3_BUCKET` and the standard AWS credential variables. It is a server-side building block, not a public file API: authorize each operation and generate or validate keys on the server. The basic `get` helper reads a whole object into memory; stream large objects instead. Logs go to stdout for Astrict to collect. Do not log tokens, headers, request bodies or private data.

## Errors

Errors show up in the project's Logs tab, grouped and counted. Nothing needs to be set up: Astrict puts `SENTRY_DSN` in every deployed service. Without it, such as in local development, nothing is sent.

- Reported: requests and jobs that crash, everything logged with `logger.error` or `logger.exception`, and errors in the browser that nothing catches (through `POST /api/errors`).
- An event is reported when its last attempt failed, not at every retry.
- Use `errors.report(error)` for an exception your code handles but you want to know about.
- Every new process calls `errors.configure()` from `app.infrastructure.errors` before anything else. Pass `hide_messages=True` when it works on data from outside, as the webhook and event processes do: their reports hold the kind of error and its place, and the message stays in `events.last_error`.
- Request bodies, headers, cookies, query strings and variable values are never sent. Do not put customer data in your own error messages.

## Layout

- `backend/app/api`: routes, identity, origin and permission dependencies.
- `backend/app/domain`: business types.
- `backend/app/services`: use cases and workload API integration.
- `backend/app/infrastructure`: database and object-storage adapters.
- `backend/migrations`: ordered PostgreSQL migrations.
- `frontend/src`: Vue interface, API client and shadcn-vue components.
- `astrict.yaml`, `access.yaml`: deployment and application roles.

The project uses the MIT license. Replace example names and policies before deploying. Validate and test each environment before releasing.
