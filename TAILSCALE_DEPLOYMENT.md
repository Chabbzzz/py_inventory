# Share the XAMPP-backed store with Tailscale Funnel

This option keeps MariaDB and uploaded photos on this Windows computer. It does
not use Neon or Render. Tailscale Funnel publishes the Reflex web app on an HTTPS
`*.ts.net` address; it does not publish MySQL. Your computer, XAMPP MySQL, Reflex,
and Tailscale must stay running while people use the site.

## 1. Prepare the computer

1. Install [Tailscale for Windows](https://tailscale.com/download/windows), sign
   in from its system-tray icon, and enable Funnel when Tailscale asks. The free
   Personal plan is intended for noncommercial use.
2. Start **MySQL** in XAMPP. Confirm that `phone_store_db` already exists. Do not
   re-import `schema.sql` into an existing database because it drops the tables.
3. Install the project Python requirements and Node.js 22.22.0 or newer if they
   are not already installed. Run these commands in PowerShell from the project
   folder:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   node --version
   ```

4. Back up `phone_store_db` and `assets/product_images/`. Before making the app
   public, inspect and rotate the seeded accounts that still use `password`:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.prepare_xampp_public
   .\.venv\Scripts\python.exe -m scripts.prepare_xampp_public --apply
   ```

   The second command prompts for a new shop password. It changes that password
   and replaces still-default demo customer passwords with random ones. It keeps
   customer rows and orders. New customers can register normally.

## 2. Start the web app

In a PowerShell terminal from this project folder:

```powershell
$env:SHOP_REGISTRATION_ENABLED = 'false'
.\.venv\Scripts\python.exe -m reflex run --env prod
```

Wait for `App running at: http://0.0.0.0:3000/`. Open
`http://localhost:3000/health/ready` and `http://localhost:3000/shop` locally.
The Alembic schema-check warning can appear because this repository's Alembic
configuration is for Neon. It is nonfatal for the existing XAMPP schema; do not
run the PostgreSQL migration against MySQL.

For sessions to survive restarts, set a long, stable `REFLEX_SECRET_KEY` in the
PowerShell environment before starting the app. Keep the value private and reuse
it on later starts.

## 3. Open the public Funnel

Open a second PowerShell terminal **as Administrator**. On Windows, Tailscale
requires an Administrator console to configure Funnel. Its installer may not
add `tailscale` to PowerShell's `PATH`, so use the executable's full path:

```powershell
& 'C:\Program Files\Tailscale\tailscale.exe' status
& 'C:\Program Files\Tailscale\tailscale.exe' funnel 3000
```

Tailscale may ask you to enable Funnel. Copy the HTTPS `*.ts.net` URL it prints,
then test `/shop`, `/admin/login`, checkout, photo uploads, and live shop updates
from another device. Anyone with the URL can reach the app. Leave this terminal
running, or configure Tailscale to keep Funnel active as a service. Do not open
the MySQL port to the internet.

To stop sharing, stop Funnel and the Reflex process. A Tailscale hostname stays
associated with the computer, but the app is available only while the computer,
its services, and internet connection are running.

Official guides: [Tailscale Funnel](https://tailscale.com/docs/features/tailscale-funnel),
[Reflex self-hosting](https://reflex.dev/docs/hosting/self-hosting/).
