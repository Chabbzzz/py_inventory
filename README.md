# Nova Mobile Phone Store

A single Reflex application for the customer storefront and the shop inventory/order dashboard. Local development defaults to XAMPP MariaDB; production uses Neon PostgreSQL, Docker, and Render. See [DEPLOYMENT.md](DEPLOYMENT.md).

To publish the app from this Windows computer while keeping XAMPP MySQL, see [TAILSCALE_DEPLOYMENT.md](TAILSCALE_DEPLOYMENT.md).

## Start locally

1. Start MySQL in XAMPP. Only for a **new installation**, import [`schema.sql`](schema.sql) with phpMyAdmin. Re-importing it drops the existing tables and data; skip this if your database already exists.
2. Install Python 3.11 or newer and the project packages:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. Start Reflex from this directory:

   ```powershell
   .\.venv\Scripts\python.exe -m reflex run
   ```

The configured database URL is `mysql+pymysql://root:@localhost:3306/phone_store_db`; change it in `rxconfig.py` if the local MariaDB user or port differs.
You can also set `DATABASE_URL` without editing the source.

Open the frontend URL printed in the terminal (normally `http://localhost:3000`). Keep the terminal and XAMPP MySQL running. These commands do not require PowerShell virtual environment activation.

## Product photos and interface

- Sign in as the shop administrator, open **Inventory**, then **Add phone** or **Edit**.
- Drop a photo into the photo area or click to select one from your computer. A preview appears; click **Save listing** to publish it.
- Photos are stored in `assets/product_images/`. JPG, PNG, and WebP are accepted, up to 5 MB and 20 million pixels. Pillow corrects orientation, resizes to at most 1600 pixels, and saves a WebP with a unique filename.
- The database stores a relative photo path. `rxconfig.py` points Reflex's upload service at that folder so newly uploaded photos can be displayed immediately. Back up this folder together with MySQL; its contents are ignored by Git.
- Cancelled editor uploads are removed. Existing saved photos are preserved when a listing is edited or archived. An external image URL is also supported.
- Customer pages include responsive product cards, saved phones, a cart summary, checkout, and order progress. Admin pages include search and filters, inventory editing, CSV exports, and order actions.
- The shop dashboard includes live sales and stock charts. Redis signals refresh other open shop sessions after committed changes, with a five-second fallback refresh. Low stock is under 5 units; over stock is 15 or more.
- The Shop phones page has a five-slide carousel with locally hosted illustrative phone imagery in `assets/hero/`. It advances automatically, offers previous/next, direct slide selection and pause controls, and links to the matching brand filter.
- Use the moon/sun button in either portal or on an account page to switch light and dark mode. Reflex saves the choice in the browser for later visits.
- Transitions respect the operating system's reduced-motion setting.

## Demo sign-in

These demo accounts come from the local MySQL `schema.sql`; the Neon schema migration creates no accounts. Rotate the shop password before publishing any migrated data. All seeded accounts use the bcrypt hash for password `password`:

| Role | Email |
| --- | --- |
| Shop admin | `admin@phonestore.local` |
| Customer | `customer1@example.com` |
| Customer | `customer2@example.com` |

Customer sign-in and registration use `/login` and `/register`. Shop sign-in and registration use `/admin/login` and `/admin/register`. Each sign-in page accepts only its own role; links below the forms let you switch portals.

Customer registration always creates a `customer`; shop registration creates a `shop` administrator. An email address can belong to only one account across both roles. Each shop account manages its own inventory and customer orders. Shop registration is disabled by default. For a private local demo only, set `SHOP_REGISTRATION_ENABLED=true` before starting Reflex.

## Routes

- `/shop` or `/`: catalog and search
- `/login`, `/register`: customer account access
- `/admin/login`, `/admin/register`: shop account access
- `/favorites`, `/cart`, `/my-orders`: customer pages
- `/profile`: edit customer name, email, phone, and address
- `/admin/dashboard`, `/admin/inventory`, `/admin/orders`: shop portal

The schema is managed by `schema.sql` for this local setup. The ORM models in `models.py` match those six tables; do not run Reflex migrations against the imported database unless you intend to manage schema changes through Alembic.
Neon PostgreSQL uses the separate `migrations/` Alembic path. Never import `schema.sql` into Neon.

Customers can use **Checkout** on a catalog or wishlist item to purchase one phone, or select which cart items to purchase. The delivery and simulated payment form opens in a modal. Direct purchases leave existing cart items in place; cart checkout removes only the purchased cart items after the order is saved.

Catalog, cart, wishlist, and order views refresh automatically about every five seconds while open. Open shop views receive Redis update signals and also refresh every five seconds as a fallback. Checkout locks and checks stock in the configured database before placing an order.

## Project layout

- `phone_store/phone_store.py`: Reflex app and routes
- `pages/`: page components for customer, authentication, and shop views
- `components/`: reusable navigation, dialogs, and form controls
- `state/`: Reflex state, events, and typed view records
- `services/`: product image validation and storage
- `models.py`, `db.py`: SQLModel tables and database session setup
- `assets/`: source styles, branding, and local product photos
- `schema.sql`, `migrate_store_ownership.sql`: database setup and the one-time legacy migration
- `.web/`: generated Reflex frontend and backend files; edit the Python source instead
- `Dockerfile`, `render.yaml`, `migrations/`, `scripts/`: production setup and migration tools
