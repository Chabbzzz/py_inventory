# Deploy Nova Mobile with Docker, Neon, and Render

This deployment uses one Docker web service on Render, a Neon PostgreSQL database, and Render Key Value for Reflex session state. Uploaded product photos live on a Render persistent disk. The web service uses one instance because Render disks cannot be shared between instances. Render terminates HTTPS; Reflex serves the frontend, API, and WebSocket on one port.

## 1. Prepare the repository and Neon

1. Put this project in a GitHub repository connected to Render. Keep `.env` files, `.web/`, and `assets/product_images/` out of Git; `.gitignore` and `.dockerignore` already cover them. Commit `reflex.lock/`. The included GitHub Actions workflow runs tests, compiles the Reflex UI, and builds the Docker image. Render waits for checks to pass before automatically deploying a commit.
2. Create a Neon project and a production branch near Render's Singapore region. From Neon **Connect**, copy two strings: the **pooled** URL for app traffic and the **direct** URL for migrations. Both should include TLS settings from Neon. Do not put either string in source files.
3. Install the updated Python requirements in your local environment:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

4. Set `DATABASE_URL` to the pooled Neon URL and `DATABASE_URL_UNPOOLED` to the direct URL in the shell or a private environment file. The app converts `postgresql://` to the psycopg driver form. Never run the MySQL `schema.sql` against Neon.
5. Create the empty Neon schema:

   ```powershell
   .\.venv\Scripts\python.exe -m alembic upgrade head
   ```

The initial Alembic revision only accepts an empty application schema. Later deploys rerun `upgrade head` safely. Future schema changes require new Alembic revisions, not a rerun of `schema.sql`.

## 2. Copy existing XAMPP data, if needed

Skip this step for a new empty store. For an existing store, back up MariaDB and `assets/product_images/`, stop writes to the old app, and then run:

```powershell
# MYSQL_SOURCE_URL must point to the existing local database.
$env:MYSQL_SOURCE_URL = 'mysql+pymysql://USER:PASSWORD@localhost:3306/phone_store_db'
.\.venv\Scripts\python.exe -m scripts.migrate_mysql_to_postgres
```

The script refuses a nonempty Neon target, copies all six tables in foreign-key order, retains IDs and password hashes, updates Postgres sequences, and verifies row counts in a single target transaction. Check users, phones, carts, and orders in Neon before letting customers use the new site. Existing photo files require a separate copy to the Render disk; the database stores only their paths. Render documents disk access and file transfer through its SSH/SFTP support.

## 3. Provision or secure the shop account

For an empty Neon store, create the first shop account. For migrated data, use the same command with the migrated shop email to rotate its password. The script refuses customer accounts and requires a password of at least 12 UTF-8 bytes. Run it with `DATABASE_URL` pointing to Neon and set `SHOP_ADMIN_EMAIL`, `SHOP_ADMIN_PASSWORD`, optionally `SHOP_ADMIN_NAME` and `SHOP_STORE_NAME` in your private shell environment:

```powershell
.\.venv\Scripts\python.exe -m scripts.create_shop_admin
```

Do this before sharing the public URL. Production shop registration is disabled by `render.yaml`; customer registration remains available. If the old demo database was copied, also remove or rotate unused demo customer accounts before using real data.

## 4. Create the Render Blueprint

1. In Render, choose **New > Blueprint** and connect the repository containing `render.yaml`. The Blueprint creates the Docker web service, paid Render Key Value, and the persistent photo disk.
2. When Render prompts for secrets, enter `DATABASE_URL` (pooled Neon URL) and `DATABASE_URL_UNPOOLED` (direct Neon URL). Render generates `REFLEX_SECRET_KEY`; retain that value across redeploys and do not change it casually.
3. Confirm the service starts on port `3000`, passes `/health/ready`, and that `/shop` and `/admin/login` load over HTTPS. The readiness route checks both Neon and Key Value. Render captures application logs; inspect failed health checks and exceptions in the service Logs view.
4. Copy old product photos, if any, into `/app/assets/product_images` on the Render disk. Verify a migrated listing's photo URL before opening the site to customers. All new uploads go to this disk.

`render.yaml` runs `alembic upgrade head` as a pre-deploy command. Render requires a paid web service for pre-deploy commands; the declared plan and persistent disk are paid resources. The production Docker image prebuilds the Reflex frontend and starts `reflex run --env prod`. Render handles TLS and WebSocket forwarding for the single web service.

The Dockerfile includes Node.js 22.24.0 and npm because Reflex 0.11 needs Node 22.22.0 or newer when compiling the frontend. If a Render build reports that the detected Node version is `None`, commit and push the updated Dockerfile, then redeploy the latest commit. The build prints the Node and npm versions before exporting the frontend.

## 5. Verify and operate

Run local checks before each push:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q rxconfig.py db.py models.py state pages phone_store services scripts migrations
```

On a staging Neon branch and Render service, complete the manual checks in [RUBRIC_CHECKLIST.md](RUBRIC_CHECKLIST.md). Test a customer checkout while an admin dashboard and order page are open in different browsers; the stock, orders, and charts should update after the commit. The stream also refreshes every five seconds if a Redis signal is missed.

Back up Neon with a direct-connection `pg_dump` or Neon recovery features. Back up the product-photo disk separately and rehearse restoring both together. Watch Render logs, health status, disk usage, and Key Value usage. A disk-backed Render service has one instance and brief downtime during deploys; move photos to object storage before scaling the web service horizontally.

## Configuration reference

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Pooled Neon PostgreSQL URL used by the app |
| `DATABASE_URL_UNPOOLED` | Direct Neon URL used by Alembic and the one-time copy |
| `REFLEX_REDIS_URL` | Injected from Render Key Value for Reflex state and live shop updates |
| `REFLEX_SECRET_KEY` | Stable session signing secret generated by Render |
| `PRODUCT_IMAGE_DIR` | Render disk path for phone uploads |
| `SHOP_REGISTRATION_ENABLED` | `false` in production |
| `PORT` | Render web port, set to `3000` |

Current platform guidance: [Reflex self-hosting](https://reflex.dev/docs/hosting/self-hosting/), [Neon SQLAlchemy](https://neon.com/docs/guides/sqlalchemy), [Render Blueprints](https://render.com/docs/blueprint-spec), [Render disks](https://render.com/docs/disks).
