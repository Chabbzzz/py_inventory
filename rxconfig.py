"""Reflex configuration for local MariaDB and hosted PostgreSQL."""

import os
from pathlib import Path

import reflex as rx
from reflex.environment import environment

# The Render disk is mounted here in production. Keep the local path as the default.
image_dir = Path(os.getenv("PRODUCT_IMAGE_DIR", str(Path(__file__).resolve().parent / "assets" / "product_images")))
os.environ["REFLEX_UPLOADED_FILES_DIR"] = str(image_dir)
# Photo writes must not restart the development backend mid-upload. Frontend
# assets still refresh normally. Relative paths avoid Windows drive separators.
excluded_paths = environment.REFLEX_HOT_RELOAD_EXCLUDE_PATHS.get()
if Path("assets") not in excluded_paths:
    environment.REFLEX_HOT_RELOAD_EXCLUDE_PATHS.set([*excluded_paths, Path("assets")])

database_url = os.getenv("DATABASE_URL", "mysql+pymysql://root:@localhost:3306/phone_store_db")
if database_url.startswith("postgres://"):
    database_url = "postgresql+psycopg://" + database_url[len("postgres://"):]
elif database_url.startswith("postgresql://"):
    database_url = "postgresql+psycopg://" + database_url[len("postgresql://"):]

config = rx.Config(
    app_name="python_inventory",
    app_module_import="phone_store.phone_store",
    db_url=database_url,
    default_color_mode="light",
    plugins=[rx.plugins.RadixThemesPlugin(theme=rx.theme(appearance="inherit", accent_color="blue", radius="large"))],
    disable_plugins=[rx.plugins.SitemapPlugin],
)
