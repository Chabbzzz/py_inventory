"""Shop workspace: overview, inventory, photo uploads, and order management."""
import reflex as rx
from components.common import empty_state, field, page_heading, product_image, status_badge
from components.sidebar import sidebar
from components.logout_dialog import logout_dialog
from components.theme_toggle import theme_toggle
from state.shop_state import ShopState as S
from state.auth_state import AuthState
from services.product_images import MAX_BYTES


def admin_shell(content, active="dashboard"):
    layout = rx.box(sidebar(active), rx.box(
        rx.el.header(rx.text("Workspace / ", {"dashboard": "Overview", "inventory": "Inventory", "orders": "Orders & sales"}[active]),
                     rx.box(theme_toggle(), rx.button(rx.icon("log_out", size=16), on_click=AuthState.request_logout_confirmation, variant="ghost", color_scheme="gray", aria_label="Sign out", class_name="mobile-admin-logout"), class_name="admin-topbar-actions"), class_name="admin-topbar"),
        rx.el.main(rx.cond(S.dashboard_loading, rx.hstack(rx.spinner(size="2"), rx.text("Loading live store data"), role="status")),
                   rx.cond(S.stream_error != "", rx.callout(S.stream_error, color_scheme="red", icon="info", role="alert")),
                   content, class_name="admin-main page-enter"), class_name="admin-content"),
        logout_dialog(), class_name="admin-layout")
    return rx.cond((AuthState.role == "shop") & (AuthState.user_id > 0), layout,
                   rx.center(rx.spinner(size="3"), min_height="100vh"))


def alert():
    return rx.cond(S.alert != "", rx.callout(S.alert, icon="info", role="status", class_name="notice"))


def kpi(label, value, icon, note, color):
    return rx.box(rx.box(rx.text(label, class_name="muted"), rx.box(rx.icon(icon, size=20), class_name="kpi-icon " + color), class_name="kpi-top"),
                  rx.text(value, class_name="kpi-value"), rx.text(note, class_name="helper-text"), class_name="panel kpi-card")


def table(headers, rows):
    return rx.box(rx.table.root(rx.table.header(rx.table.row(*[rx.table.column_header_cell(h) for h in headers])),
                               rx.table.body(rows), width="100%"), class_name="table-scroll")


def dashboard_page():
    recent = table(["Order", "Customer", "Total", "Status"], rx.foreach(S.orders[:5], lambda o: rx.table.row(
        rx.table.cell(rx.link(o["order_number"], href="/admin/orders")), rx.table.cell(o["customer"]),
        rx.table.cell(rx.text(o["total"], weight="medium")), rx.table.cell(status_badge(o["status"])), key=o["id"])))
    return admin_shell(rx.fragment(
        page_heading("STORE OVERVIEW", "Overview", "Sales, orders, stock, and recent activity.",
                     rx.link(rx.icon("plus", size=17), "Manage inventory", href="/admin/inventory", class_name="primary-link")),
        rx.box(kpi("Total revenue", S.kpis["revenue"], "wallet", "Excludes cancelled orders", "blue"),
               kpi("Total orders", S.kpis["orders"], "shopping_bag", "All customer orders", "violet"),
               kpi("Low stock", S.kpis["low_stock"], "triangle_alert", "Active listings with fewer than 5", "amber"),
               kpi("Active phones", S.kpis["active_phones"], "smartphone", "Available on your storefront", "green"), class_name="kpi-grid"),
        rx.box(
            rx.box(rx.heading("Sales over the last 7 days", size="5"),
                rx.recharts.bar_chart(
                    rx.recharts.cartesian_grid(stroke_dasharray="3 3"),
                    rx.recharts.x_axis(data_key="label"), rx.recharts.y_axis(),
                    rx.recharts.tooltip(), rx.recharts.bar(data_key="value", fill="#2563eb"),
                    data=S.sales_chart, width="100%", height=240), class_name="panel analytics-panel"),
            rx.box(rx.heading("Current stock levels", size="5"),
                rx.recharts.bar_chart(
                    rx.recharts.cartesian_grid(stroke_dasharray="3 3"),
                    rx.recharts.x_axis(data_key="label"), rx.recharts.y_axis(allow_decimals=False),
                    rx.recharts.tooltip(), rx.recharts.bar(data_key="value", fill="#16a34a"),
                    data=S.stock_chart, width="100%", height=240),
                rx.text("Low: under 5 | Over: 15 or more", class_name="helper-text"),
                class_name="panel analytics-panel"), class_name="dashboard-columns"),
        rx.box(rx.box(rx.box(rx.heading("Recent orders", size="5"), rx.link("View all", href="/admin/orders"), class_name="panel-heading"),
                      rx.cond(S.orders.length() > 0, recent, empty_state("package", "No orders yet", "New customer orders will appear here.")), class_name="panel"),
               rx.box(rx.box(rx.heading("Needs attention", size="5"), rx.badge(S.low_stock_items.length(), color_scheme="amber"), class_name="panel-heading"),
                      rx.text("Keep these popular shelves stocked.", class_name="muted attention-caption"),
                      rx.cond(S.low_stock_items.length() > 0, rx.box(rx.foreach(S.low_stock_items, lambda p: rx.box(
                          rx.box(rx.icon("smartphone", size=18), class_name="low-stock-icon"), rx.text(p["label"], weight="medium"),
                          rx.badge(p["stock"], " left", color_scheme="amber"), class_name="low-stock-row")), class_name="low-stock-list"),
                          empty_state("circle_check", "No low-stock phones", "Active listings with fewer than 5 units appear here.")),
                      rx.link("Review inventory", rx.icon("arrow_right", size=16), href="/admin/inventory", class_name="panel-footer-link"), class_name="panel"),
               class_name="dashboard-columns"),
    ))


def editor():
    photo_upload = rx.upload(
        rx.box(rx.icon("image_plus", size=25), class_name="upload-icon"),
        rx.text("Drop a photo here, or click to browse", weight="medium"),
        rx.text("JPG, PNG or WebP · Up to 5 MB", class_name="helper-text"),
        id="product-photo", multiple=False, max_files=1, max_size=MAX_BYTES,
        accept={"image/jpeg": [".jpg", ".jpeg"], "image/png": [".png"], "image/webp": [".webp"]},
        on_drop=S.upload_image(rx.upload_files(upload_id="product-photo")),
        disabled=S.upload_busy, class_name="upload-zone", padding="1.25rem", border="1px dashed #CBD5E1", border_radius="12px",
    )
    return rx.dialog.root(rx.dialog.content(
        rx.dialog.title(rx.cond(S.editing_id > 0, "Edit phone listing", "Add a new phone")),
        rx.dialog.description("Enter the model, specifications, price, stock, and photo."),
        rx.cond(S.editor_error != "", rx.callout(S.editor_error, color_scheme="red", icon="info", role="alert", margin_top="16px")),
        rx.form(rx.box(rx.icon("info", size=18), rx.text("Listing guide: enter the exact model and RAM/storage variant, price in Philippine pesos, and up to 20 units in stock."), class_name="listing-guide"),
            rx.box(
            field("Brand", rx.input(name="brand", placeholder="e.g. Samsung", value=S.editor_brand, on_change=S.set_editor_brand, required=True, max_length=50, size="3")),
            rx.box(field("Model", rx.input(name="model", placeholder="e.g. Galaxy S24", value=S.editor_model, on_change=S.set_editor_model, required=True, max_length=100, size="3")),
                   rx.text("Use the phone's model name, such as iPhone 15 or Galaxy S24.", class_name="product-field-hint"), class_name="guided-field"),
            rx.box(field("RAM / storage", rx.input(name="specs", placeholder="e.g. 8GB RAM / 256GB", value=S.editor_specs, on_change=S.set_editor_specs, max_length=100, size="3")),
                   rx.text("Example: 8GB RAM / 256GB storage.", class_name="product-field-hint"), class_name="guided-field"),
            field("Condition", rx.select(["Brand New", "Pre-owned"], name="condition", value=S.editor_condition, on_change=S.set_editor_condition, size="3")),
            rx.box(field("Price (PHP)", rx.input(name="price", type="number", min=0, max=99999999.99, step="0.01", placeholder="e.g. 15990.00", value=S.editor_price, on_change=S.set_editor_price, required=True, size="3")),
                   rx.text("Enter the selling price in pesos, without a ₱ sign.", class_name="product-field-hint"), class_name="guided-field"),
            rx.box(field("Stock quantity", rx.input(name="stock", type="number", min=0, max=20, step="1", value=S.editor_stock, on_change=S.set_editor_stock, required=True, size="3")),
                   rx.text("0 marks the phone sold out. Maximum: 20 units.", class_name="product-field-hint"), class_name="guided-field"),
            class_name="form-grid"),
            field("Description", rx.text_area(name="description", placeholder="What makes this phone a great pick?", value=S.editor_description, on_change=S.set_editor_description, rows="3")),
            rx.box(rx.text("Product photo", class_name="field-label"),
                rx.cond(S.editor_image_url != "", rx.box(product_image(S.editor_image_url, "Product photo preview", "upload-preview"),
                        rx.box(rx.text("Your listing photo", weight="medium"), rx.text("Shown on the storefront and in carts.", class_name="helper-text"),
                               rx.button("Remove photo", type="button", on_click=S.remove_editor_image, disabled=S.upload_busy, variant="soft", color_scheme="gray", size="1")), class_name="upload-preview-row")),
                photo_upload,
                rx.cond(S.upload_message != "", rx.hstack(rx.cond(S.upload_busy, rx.spinner(size="1"), rx.icon("circle_check", size=15)), rx.text(S.upload_message), class_name="upload-status", role="status")),
                field("Or paste an image URL", rx.input(placeholder="https://example.com/phone.jpg", value=S.editor_image_url, on_change=S.set_editor_image_url, max_length=255, disabled=S.upload_busy, size="2")),
                class_name="photo-field"),
            rx.box(rx.button("Cancel", type="button", on_click=S.close_editor(False), disabled=S.upload_busy, variant="soft", color_scheme="gray", size="3"),
                   rx.button(rx.icon("check", size=17), "Save listing", type="submit", disabled=S.upload_busy, size="3"), class_name="dialog-actions"),
            on_submit=S.save_phone, class_name="stack-form"),
        class_name="editor-dialog"), open=S.editor_open, on_open_change=S.close_editor)


def inventory_row(p):
    return rx.table.row(
        rx.table.cell(rx.box(product_image(p["image_url"], p["model"], "table-image"),
                            rx.box(rx.text(p["brand"] + " " + p["model"], weight="medium"), rx.text(p["specs"], class_name="muted small")), class_name="table-product")),
        rx.table.cell(rx.badge(p["condition"], color_scheme="gray", variant="soft")), rx.table.cell(p["price"]),
        rx.table.cell(rx.vstack(
            rx.badge(p["stock"], color_scheme=rx.cond(p["stock"] < 5, "amber", rx.cond(p["stock"] >= 15, "orange", "green")), variant="soft"),
            rx.cond(p["is_active"], rx.badge(rx.cond(p["stock"] < 5, "Low stock", rx.cond(p["stock"] >= 15, "Over stock", "Healthy")),
                color_scheme=rx.cond(p["stock"] < 5, "amber", rx.cond(p["stock"] >= 15, "orange", "green")), variant="soft")),
            spacing="1", align="start")),
        rx.table.cell(rx.badge(rx.cond(p["is_active"], "Active", "Archived"), color_scheme=rx.cond(p["is_active"], "blue", "gray"), variant="soft")),
        rx.table.cell(rx.hstack(rx.button(rx.icon("pencil", size=15), "Edit", on_click=S.edit_phone(p["id"]), variant="soft", size="1"),
            rx.cond(p["is_active"], rx.button(rx.icon("archive", size=15), "Archive", on_click=S.archive_phone(p["id"]), variant="ghost", color_scheme="gray", size="1"),
                    rx.button(rx.icon("archive_restore", size=15), "Restore", on_click=S.restore_phone(p["id"]), variant="ghost", size="1")), align="center", spacing="3")), key=p["id"])


def inventory_page():
    return admin_shell(rx.fragment(
        page_heading("PRODUCT LISTINGS", "Inventory", "Manage phone listings, photos, and stock.",
                     rx.hstack(rx.button(rx.icon("download", size=17), "Export CSV", on_click=S.export_inventory, variant="surface", color_scheme="gray", size="3"),
                               rx.button(rx.icon("plus", size=17), "Add phone", on_click=S.new_phone, size="3"), wrap="wrap")),
        alert(), rx.box(rx.box(
            rx.input(rx.input.slot(rx.icon("search", size=18)), placeholder="Search phones…", value=S.inventory_search, on_change=S.set_inventory_search, aria_label="Search inventory", size="3", class_name="catalog-search"),
            rx.select(["All listings", "Active", "Archived", "Low stock", "Over stock"], value=S.inventory_filter, on_change=S.set_inventory_filter, size="3", aria_label="Filter inventory"), class_name="table-toolbar"),
            rx.cond(S.visible_inventory.length() > 0, table(["Phone", "Condition", "Price", "Stock", "Visibility", "Actions"], rx.foreach(S.visible_inventory, inventory_row)),
                    empty_state("smartphone", "No listings to show", "Add a phone or adjust your search and filters.")),
            rx.text(S.visible_inventory.length(), " listings · Archived phones are hidden from the store.", class_name="table-footnote"), class_name="panel"),
        editor(),
    ), "inventory")


def order_actions(order_id, status):
    return rx.hstack(
        rx.match(status,
                 ("Pending", rx.button("Confirm order", on_click=S.update_order_status(order_id, "Confirmed"), size="2")),
                 ("Confirmed", rx.button("Mark shipped", on_click=S.update_order_status(order_id, "Shipped"), size="2")),
                 ("Shipped", rx.button("Mark completed", on_click=S.update_order_status(order_id, "Completed"), size="2")), rx.fragment()),
        rx.cond((status == "Pending") | (status == "Confirmed"),
                rx.alert_dialog.root(rx.alert_dialog.trigger(rx.button("Cancel order", variant="soft", color_scheme="red", size="2")),
                    rx.alert_dialog.content(rx.alert_dialog.title("Cancel this order?"),
                        rx.alert_dialog.description("The order will be cancelled and its items returned to available stock. This cannot be undone."),
                        rx.box(rx.alert_dialog.cancel(rx.button("Keep order", variant="soft", color_scheme="gray")),
                               rx.alert_dialog.action(rx.button("Cancel order", color_scheme="red", on_click=S.update_order_status(order_id, "Cancelled"))), class_name="dialog-actions")))),
        wrap="wrap", spacing="3")


def order_detail():
    o = S.selected_order
    return rx.dialog.root(rx.dialog.content(rx.dialog.title(o["number"]),
        rx.dialog.description("Order details, delivery information, and payment reference."),
        rx.box(status_badge(o["status"]), class_name="detail-status"),
        rx.box(rx.heading("Delivery details", size="4"), rx.text(o["recipient"], weight="medium"), rx.text(o["contact"]), rx.text(o["address"]), class_name="detail-section"),
        rx.box(rx.heading("Purchased items", size="4"), rx.foreach(o["items"], lambda item: rx.text(item, class_name="receipt-item")), class_name="detail-section"),
        rx.box(rx.heading("Payment", size="4"), rx.text(o["payment"]), rx.text("Reference: ", o["payment_ref"], class_name="muted"), class_name="detail-section"),
        order_actions(o["id"], o["status"]),
        rx.box(rx.dialog.close(rx.button("Close details", variant="soft", color_scheme="gray")), class_name="dialog-actions"), class_name="order-detail-dialog"),
        open=S.selected_order_open, on_open_change=S.close_order_detail)


def admin_orders_page():
    def row(o):
        return rx.table.row(rx.table.cell(rx.text(o["order_number"], weight="medium"), rx.text(o["date"], class_name="muted small")),
            rx.table.cell(rx.text(o["customer"], weight="medium"), rx.text(o["email"], class_name="muted small")),
            rx.table.cell(o["total"]), rx.table.cell(rx.text(o["payment"], class_name="small")), rx.table.cell(status_badge(o["status"])),
            rx.table.cell(rx.button("View order", rx.icon("arrow_up_right", size=14), on_click=S.choose_order(o["id"]), variant="soft", size="1")), key=o["id"])
    return admin_shell(rx.fragment(
        page_heading("FROM CHECKOUT TO DELIVERY", "Orders & sales", "Keep every customer order moving forward.",
                     rx.button(rx.icon("download", size=17), "Export sales", on_click=S.export_sales, size="3", variant="surface", color_scheme="gray")),
        alert(), rx.box(rx.box(rx.input(rx.input.slot(rx.icon("search", size=18)), placeholder="Search order or customer…", value=S.order_search,
                            on_change=S.set_order_search, aria_label="Search orders", size="3", class_name="catalog-search"),
                    rx.select(["All statuses", "Pending", "Confirmed", "Shipped", "Completed", "Cancelled"], value=S.order_filter, on_change=S.set_order_filter, size="3", aria_label="Filter orders"), class_name="table-toolbar"),
            rx.cond(S.visible_orders.length() > 0, table(["Order", "Customer", "Total", "Payment", "Status", "Details"], rx.foreach(S.visible_orders, row)),
                    empty_state("package", "No orders to show", "New orders will appear here. Try adjusting your filters.")),
            rx.text(S.visible_orders.length(), " orders", class_name="table-footnote"), class_name="panel"), order_detail(),
    ), "orders")
