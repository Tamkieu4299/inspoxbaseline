# Storefront / Admin HTTP API

Machine-readable schema: **[openapi.json](./openapi.json)** (import into Postman, Insomnia, or use with Swagger UI).

Interactive explorer when running the stack locally: **http://localhost:8000/docs**

## Base URL (production)

| Environment | Base URL |
|-------------|----------|
| Baseline Club | `https://baselineclub.vn/api` |
| INSPO (same backend, different tenant) | Use host for your INSPO domain + `/api`, or Baseline host with `X-Tenant` |

All paths below are relative to `/api` (e.g. login is `POST /api/admin/auth/login`).

## Authentication (admin)

1. **Login**

   `POST /api/admin/auth/login`

   ```json
   { "username": "<admin_username>", "password": "<password>" }
   ```

   Response includes `access_token`, `tenant` (default tenant for this session), and `accessible_tenants`.

2. **Authorized requests**

   Header: `Authorization: Bearer <access_token>`

3. **Tenant scope**

   Most admin routes are scoped to one shop. Send the tenant **slug**:

   Header: `X-Tenant: baseline`  
   (or `shop1` for INSPO)

   Superadmin accounts can access multiple tenants; always set `X-Tenant` when working on Baseline Club.

4. **Current user**

   `GET /api/admin/auth/me` — same headers as above.

## Public / storefront API

No login required. Same base URL; use `X-Tenant: baseline` if the host does not imply the tenant.

Examples: `GET /api/products`, `GET /api/categories`, `GET /api/home`, `POST /api/orders`.

## Admin API (catalog & config)

Prefix: `/api/admin/…` — requires Bearer token + tenant access.

| Area | Prefix (under `/api/admin`) |
|------|-----------------------------|
| Products | `/products` |
| Categories | `/categories` |
| Collections | `/collections` |
| Media | `/media` (upload: `POST /api/admin/media/upload`) |
| Homepage | `/home` |
| Brand editorial | `/editorial` |
| Pages | `/pages` |
| Blog | `/blog-posts` |
| Site settings | `/site` |
| Quizzes | `/quizzes` |
| Orders | `/orders` |
| Analytics | `/analytics/…` |
| Auctions | `/auctions/…` (separate router) |
| Tenants (superadmin) | `/tenants` |
| Admin users (superadmin) | `/users` |

Request and response bodies are defined in **openapi.json** (`components.schemas`).

## Health

`GET /api/health` → `{ "status": "ok" }`

## Notes

- **Credentials** are not in this repo. Your team lead shares admin username/password separately.
- **Optional product fields:** use `null` for empty `category_id` / `collection_id`, not `""`.
- **Price:** `retail_price_exact: true` keeps the exact VND amount; `false` rounds to the nearest 10,000₫ on save.