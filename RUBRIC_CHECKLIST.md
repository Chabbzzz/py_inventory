# 135-point project rubric acceptance checklist

These checks correspond to the supplied four-page rubric. Code presence alone is not a grade. Mark each item complete only after it passes on the deployed staging site.

| Criterion | Points | Implementation to inspect | Deployment acceptance check |
| --- | ---: | --- | --- |
| Authentication and role control | 20 | `state/auth_state.py`, `phone_store/phone_store.py` | Customer cannot access admin routes or actions; shop cannot access customer checkout; direct URL entry and reload preserve the correct role. |
| Admin inventory CRUD and stock | 25 | `state/shop_state.py`, `pages/admin.py` | Create, view, edit, archive, and restore a phone; verify sold out, low stock under 5, healthy stock, and over stock at 15 or more. |
| User cart and checkout | 20 | `state/customer_state.py` | Add a phone, change quantity, verify total, submit an order, and confirm only purchased cart items are removed. Test insufficient stock and concurrent purchases. |
| Live stock and admin orders | 15 | `services/shop_updates.py`, `ShopState.watch_shop_updates` | Keep a separate admin browser open; customer checkout must change stock and the admin order view promptly without a manual refresh. Disconnect Redis once and verify the five-second fallback. |
| Reflex architecture | 10 | `pages/`, `components/`, `state/`, `services/`, typed records | Review role checks in event handlers, module boundaries, and type annotations; no database model or connection object should enter frontend state. |
| Responsive UI and feedback | 10 | `assets/`, `pages/` | Test 360 px phone, tablet, and desktop widths; no horizontal page overflow; form validation, toasts, badges, and loading/error feedback remain readable. |
| Data charts and async streaming | 15 | dashboard `rx.recharts`, `_read_analytics`, background stream | Place and cancel orders; charts change from database data. Verify the background task does not block other UI actions and displays an error when the database fails. |
| State optimization | 10 | `ShopState` cached vars, backend-only watcher and image path, threaded reads | Search/filter and dashboard remain responsive with realistic records; inspect WebSocket payload size and query volume before increasing poll frequency. |
| Deployment and observability | 10 | `Dockerfile`, `render.yaml`, `/health/ready`, `DEPLOYMENT.md` | Clean Render build, Neon migration, HTTPS/WebSocket access, healthy probes, logs, persistent photos, and a tested backup restore. |

Six automated tests in `tests/test_core_workflows.py` cover successful checkout, insufficient stock, cancellation restock, role denial, closed shop registration, and analytics calculations. They do not replace multi-user browser and hosted deployment checks.
