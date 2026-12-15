"""Customer catalog, wishlist, checkout, and digital receipts."""
import reflex as rx
from components.common import empty_state, field, page_heading, product_image, status_badge
from components.navbar import navbar
from state.customer_state import CustomerState as C


def shell(content, active="shop"):
    refresh_event = {"shop": C.poll_catalog, "favorites": C.poll_favorites,
                     "cart": C.poll_cart, "orders": C.poll_orders,
                     "profile": C.poll_cart}[active]
    layout = rx.box(navbar(active), rx.el.main(content, class_name="store-main page-enter"),
                  rx.moment(interval=5000, on_change=refresh_event, style={"display": "none"}),
                  checkout_dialog(), rx.toast.provider(position="bottom-right", rich_colors=True, close_button=True),
                  class_name="customer-site")
    if active == "shop":
        return layout
    return rx.cond((C.role == "customer") & (C.user_id > 0), layout,
                   rx.center(rx.spinner(size="3"), min_height="100vh"))


def notice():
    return rx.cond(C.notice != "", rx.callout(C.notice, icon="info", class_name="notice", role="status"))


def phone_card(phone):
    return rx.box(
        rx.box(product_image(phone["image_url"], phone["brand"] + " " + phone["model"]),
               rx.badge(phone["condition"], variant="surface", color_scheme="gray", class_name="condition-badge"),
               rx.button(rx.icon("heart", size=19, fill=rx.cond(phone["favorite"], "currentColor", "none")),
                         on_click=C.toggle_favorite(phone["id"]), aria_label=rx.cond(phone["favorite"], "Remove from favorites", "Save to favorites"),
                         class_name=rx.cond(phone["favorite"], "favorite-button saved", "favorite-button"), variant="surface", color_scheme="gray"),
               class_name="product-media"),
        rx.box(rx.text("Sold by ", phone["store_name"], class_name="product-store"),
               rx.text(phone["brand"], class_name="product-brand"), rx.heading(phone["model"], size="5"),
               rx.text(phone["specs"], class_name="product-specs"), rx.text(phone["description"], class_name="product-description"),
               rx.box(rx.text(phone["price_label"], class_name="product-price"),
                      rx.text(rx.cond(phone["stock"] > 0, phone["stock"].to_string() + " in stock", "Sold out"),
                              class_name=rx.cond(phone["stock"] > 0, "stock-label", "stock-label sold-out")), class_name="product-price-row"),
               rx.box(rx.button(rx.icon("shopping_bag", size=17), "Add to cart",
                         on_click=C.add_to_cart(phone["id"]), disabled=phone["stock"] <= 0, variant="soft", size="3", width="100%"),
                      rx.button(rx.icon("credit_card", size=17), rx.cond(phone["stock"] > 0, "Checkout", "Out of stock"),
                         on_click=C.open_checkout(phone["id"]), disabled=phone["stock"] <= 0, size="3", width="100%"), class_name="product-actions"),
               class_name="product-body"), class_name="product-card", key=phone["id"],
    )


FEATURED_SLIDES = (
    ("Apple", "Explore iPhone.", "Browse new and pre-owned Apple listings.", "apple.png", "Silver smartphone on a deep blue studio background"),
    ("Samsung", "Explore Galaxy.", "See Samsung phones from local stores.", "samsung.png", "Graphite smartphones on an indigo studio background"),
    ("Google", "Explore Pixel.", "Browse the Google phones in our catalog.", "google.png", "Sage green smartphone on a teal studio background"),
    ("OnePlus", "Explore OnePlus.", "Shop OnePlus phones from local stores.", "oneplus.png", "Black smartphone on a deep red studio background"),
    ("OPPO", "Explore OPPO.", "Find OPPO phones in the collection.", "oppo.png", "Pearl-white smartphone on a plum studio background"),
)


def featured_slide(index: int, brand: str, title: str, description: str, image: str, image_alt: str):
    active = C.hero_index == index
    return rx.box(
        rx.image(src=f"/hero/{image}?v=2", alt=image_alt, loading="eager",
                 class_name="feature-slide-image"),
        rx.box(class_name="feature-slide-shade"),
        rx.box(
            rx.text(f"FEATURED  /  0{index + 1}", class_name="feature-slide-kicker"),
            rx.text(brand.upper(), class_name="feature-slide-brand"),
            rx.heading(title, class_name="feature-slide-title"),
            rx.text(description, class_name="feature-slide-description"),
            rx.link(f"Explore {brand}", rx.icon("arrow_up_right", size=18), href="#collection",
                    on_click=C.show_featured_brand(brand), tab_index=rx.cond(active, 0, -1),
                    class_name="feature-slide-link"),
            rx.text(f"0{index + 1} / 05", class_name="feature-slide-counter"),
            class_name="feature-slide-copy",
        ),
        class_name=rx.cond(active, "feature-slide active", "feature-slide"),
        aria_hidden=rx.cond(active, "false", "true"),
    )


def featured_carousel():
    return rx.box(
        *[featured_slide(index, *slide) for index, slide in enumerate(FEATURED_SLIDES)],
        rx.box(
            rx.box(*[
                rx.button(rx.box(class_name="feature-dot-fill"),
                          on_click=C.select_hero_slide(index), type="button",
                          aria_label=f"Show {slide[0]} slide",
                          aria_current=rx.cond(C.hero_index == index, "true", "false"),
                          class_name=rx.cond(C.hero_index == index, "feature-dot active", "feature-dot"))
                for index, slide in enumerate(FEATURED_SLIDES)
            ], class_name="feature-dots"),
            rx.box(
                rx.button(rx.cond(C.hero_paused, rx.icon("play", size=16), rx.icon("pause", size=16)),
                          on_click=C.toggle_hero_pause, type="button",
                          aria_label=rx.cond(C.hero_paused, "Play featured carousel", "Pause featured carousel"),
                          class_name="feature-arrow feature-pause"),
                rx.button(rx.icon("arrow_left", size=18), on_click=C.previous_hero_slide,
                          type="button", aria_label="Previous featured phone", class_name="feature-arrow"),
                rx.button(rx.icon("arrow_right", size=18), on_click=C.next_hero_slide,
                          type="button", aria_label="Next featured phone", class_name="feature-arrow"),
                class_name="feature-arrows",
            ),
            class_name="feature-controls",
        ),
        rx.moment(interval=6500, on_change=C.advance_hero_slide, style={"display": "none"}),
        class_name="featured-carousel", role="region", aria_label="Featured phone brands",
    )


def storefront():
    return shell(rx.fragment(
        featured_carousel(),
        rx.box(page_heading("PHONES", "Browse phones", "Search by brand or model, then sort by price."),
               rx.box(
                   rx.el.aside(
                       rx.box(rx.heading("Filter products", size="4"), rx.icon("sliders_horizontal", size=18), class_name="filter-heading"),
                       field("Search the collection", rx.input(rx.input.slot(rx.icon("search", size=17)), placeholder="Brand or model", value=C.search_text,
                             on_change=C.set_search, aria_label="Search phones", size="3", class_name="catalog-search")),
                       rx.text("Shop by brand", class_name="field-label"),
                       rx.box(rx.foreach(C.brands, lambda brand: rx.button(
                           rx.text(rx.cond(brand == "All", "All brands", brand)), rx.icon("chevron_right", size=14),
                           on_click=C.set_brand(brand), variant="ghost", color_scheme="gray",
                           class_name=rx.cond(C.brand_filter == brand, "filter-pill selected", "filter-pill"), key=brand)), class_name="brand-filters"),
                       rx.button(rx.icon("rotate_ccw", size=15), "Reset filters", on_click=C.reset_filters, variant="soft", color_scheme="gray", width="100%"),
                       class_name="catalog-sidebar", aria_label="Product filters"),
                   rx.box(
                       rx.box(rx.box(rx.heading(rx.cond(C.brand_filter == "All", "All phones", C.brand_filter + " phones"), size="5"),
                                     rx.text(C.visible_phones.length(), " products", class_name="muted")),
                              field("Sort by", rx.select(["Recommended", "Price: low to high", "Price: high to low"], value=C.sort_order,
                                    on_change=C.set_sort, size="3", aria_label="Sort phones")), class_name="catalog-results-toolbar"),
                       notice(),
                       rx.cond(C.visible_phones.length() > 0, rx.box(rx.foreach(C.visible_phones, phone_card), class_name="product-grid"),
                               empty_state("search", "No phones found", "Try a different brand or a shorter search.", rx.button("Clear filters", on_click=C.reset_filters))),
                       class_name="catalog-results"),
                   class_name="catalog-layout"),
               id="collection", class_name="collection-section"),
    ))


def favorites_page():
    return shell(rx.fragment(page_heading("WISHLIST", "Saved phones", "Phones you have saved."), notice(),
        rx.cond(C.favorites.length() > 0, rx.box(rx.foreach(C.favorites, phone_card), class_name="product-grid"),
                empty_state("heart", "Room for your favorites", "Tap the heart on a phone to save it here.", rx.link("Explore phones", href="/shop", class_name="primary-link")))), "favorites")


def cart_line(row):
    return rx.box(rx.box(rx.checkbox(checked=row["selected"], on_change=lambda checked: C.set_cart_selected(row["id"], checked),
                                      aria_label="Select " + row["brand"] + " " + row["model"] + " for checkout"), class_name="cart-select"),
        product_image(row["image_url"], row["model"], "cart-image"),
        rx.box(rx.text("Sold by ", row["store_name"], class_name="product-store"),
               rx.text(row["brand"], class_name="product-brand"), rx.heading(row["model"], size="4"),
               rx.text(row["specs"], class_name="muted small"), rx.text(row["price_label"], weight="medium"), class_name="cart-product-info"),
        rx.box(rx.button(rx.icon("minus", size=15), on_click=C.set_quantity(row["id"], row["quantity"] - 1), disabled=row["quantity"] <= 1,
                         aria_label="Decrease quantity", variant="ghost", color_scheme="gray"),
               rx.text(row["quantity"], class_name="quantity-value"),
               rx.button(rx.icon("plus", size=15), on_click=C.set_quantity(row["id"], row["quantity"] + 1), disabled=(row["quantity"] >= row["stock"]) | (row["quantity"] >= 20),
                         aria_label="Increase quantity", variant="ghost", color_scheme="gray"), class_name="quantity-stepper"),
        rx.box(rx.text(row["line_total_label"], weight="bold"),
               rx.button("Remove", on_click=C.remove_from_cart(row["id"]), variant="ghost", color_scheme="gray", size="1"), class_name="cart-line-total"),
        class_name=rx.cond(row["selected"], "cart-line selected", "cart-line"), key=row["id"],
    )


def checkout_dialog():
    return rx.dialog.root(rx.dialog.content(
        rx.box(
            rx.box(rx.text("CHECKOUT", class_name="checkout-kicker"),
                   rx.dialog.title("Place your order"),
                   rx.dialog.description("Confirm your delivery and payment details."),
                   class_name="checkout-heading-copy"),
            rx.dialog.close(rx.button(rx.icon("x", size=18), type="button", variant="ghost",
                                      color_scheme="gray", aria_label="Close checkout", class_name="checkout-close")),
            class_name="checkout-heading",
        ),
        rx.box(
            rx.box(rx.text("ORDER SUMMARY", class_name="checkout-kicker"),
                   rx.text(rx.cond(C.checkout_phone_id > 0, C.checkout_product, "Selected cart phones"),
                           weight="medium", class_name="checkout-summary-title"),
                   rx.cond(C.checkout_phone_id > 0,
                           rx.text("1 phone", class_name="checkout-summary-count"),
                           rx.text(C.selected_cart_lines, " products · ", C.selected_cart_count, " units",
                                   class_name="checkout-summary-count")),
                   class_name="checkout-summary-copy"),
            rx.text(rx.cond(C.checkout_phone_id > 0, C.checkout_price, C.subtotal_label),
                    weight="bold", class_name="checkout-summary-total"),
            rx.box(rx.icon("store", size=14), rx.text("Sold by ", C.checkout_store_name), class_name="checkout-store"),
            class_name="checkout-modal-summary",
        ),
        rx.cond(C.checkout_error != "", rx.callout(C.checkout_error, color_scheme="red", icon="info", role="alert", class_name="checkout-error")),
        rx.form(
            rx.box(
                rx.box(
                    field("Full name", rx.input(name="recipient_name", default_value=C.full_name, required=True,
                                                max_length=100, auto_complete="name", size="3")),
                    field("Contact number", rx.input(name="contact_number", type="tel", placeholder="09XX XXX XXXX",
                                                     value=C.checkout_contact, on_change=C.set_checkout_contact,
                                                     required=True, max_length=20, auto_complete="tel", size="3")),
                    class_name="checkout-form-row",
                ),
                rx.box(field("Delivery address", rx.text_area(name="shipping_address",
                    placeholder="House number, street, barangay, city, postal code", value=C.checkout_address,
                    on_change=C.set_checkout_address, required=True, rows="2")),
                    rx.text("Your saved address is filled in. Edit it for this order if needed.",
                            class_name="checkout-address-hint"), class_name="checkout-address-block"),
                rx.box(
                    field("Payment method", rx.select(["Cash on Delivery", "GCash / E-Wallet Simulation", "Bank Transfer Simulation"],
                                                      name="payment_method", value=C.payment_method,
                                                      on_change=C.set_payment_method, size="3")),
                    rx.cond(C.payment_method != "Cash on Delivery",
                            field("Demo reference", rx.input(name="payment_ref", placeholder="e.g. DEMO-123456",
                                                           required=True, max_length=100, size="3"))),
                    class_name="checkout-form-row checkout-payment-row",
                ),
                class_name="checkout-fields",
            ),
            rx.box(
                rx.text("Demo checkout · No real payment is collected.", class_name="checkout-demo-note"),
                rx.box(
                    rx.dialog.close(rx.button("Cancel", type="button", variant="outline", color_scheme="gray",
                                              class_name="checkout-cancel")),
                    rx.button("Place order", rx.icon("arrow_right", size=17), type="submit", size="3",
                              class_name="checkout-submit"),
                    class_name="checkout-actions",
                ), class_name="checkout-footer",
            ),
            on_submit=C.checkout, class_name="checkout-form",
        ),
        class_name="checkout-modal"), open=C.checkout_open, on_open_change=C.close_checkout)


def cart_page():
    return shell(rx.fragment(page_heading("YOUR CART", "Your shopping bag", "Select the phones you want to check out."), notice(),
        rx.cond(C.cart.length() > 0,
            rx.box(rx.box(rx.box(rx.box(rx.checkbox(checked=C.all_cart_selected, on_change=C.select_all_cart, aria_label="Select all cart phones"),
                                         rx.text("Select all"), class_name="cart-select-all"),
                                  rx.text(C.selected_cart_lines, " of ", C.cart.length(), " selected", class_name="muted small"), class_name="cart-selection-toolbar"),
                              rx.box(rx.foreach(C.cart, cart_line), class_name="panel cart-items"), class_name="cart-main"),
                   rx.box(rx.heading("Order summary", size="5"), rx.box(rx.text("Selected items"), rx.text(C.selected_cart_count), class_name="summary-row"),
                          rx.box(rx.text("Subtotal"), rx.text(C.subtotal_label), class_name="summary-row"),
                          rx.box(rx.text("Delivery"), rx.text("Arranged by the store"), class_name="summary-row small"),
                          rx.box(rx.text("Total", weight="bold"), rx.text(C.subtotal_label, class_name="product-price"), class_name="summary-row summary-total"),
                          rx.button("Checkout selected", rx.icon("arrow_right", size=17), on_click=C.open_checkout(0),
                                    disabled=C.selected_cart_count == 0, size="3", width="100%"),
                          rx.text("Unselected phones will stay in your cart.", class_name="helper-text"),
                          rx.link(rx.icon("arrow_left", size=16), "Continue shopping", href="/shop", class_name="back-link"), class_name="panel cart-summary"), class_name="cart-layout"),
            empty_state("shopping_bag", "Your cart is empty", "Add a phone to start an order.", rx.link("Browse phones", href="/shop", class_name="primary-link")))), "cart")


def profile_page():
    return shell(rx.fragment(
        rx.box(
            page_heading("YOUR ACCOUNT", "My profile", "Manage your contact and delivery details."),
            rx.box(
                rx.cond(C.profile_message != "", rx.callout(
                    C.profile_message, icon="info", color_scheme=rx.cond(C.profile_error, "red", "green"),
                    role="status", class_name="profile-message")),
                rx.form(
                    rx.box(
                        rx.box(rx.heading("Personal information", size="3"), class_name="profile-section-heading"),
                        rx.box(
                            field("Full name", rx.input(name="full_name", default_value=C.profile_name, required=True, max_length=100, auto_complete="name", size="3")),
                            field("Email address", rx.input(name="email", default_value=C.profile_email, type="email", required=True, max_length=120, auto_complete="email", size="3")),
                            field("Phone number", rx.input(name="phone", default_value=C.profile_phone, type="tel", max_length=20, auto_complete="tel", size="3")),
                            class_name="profile-fields"),
                        class_name="profile-section"),
                    rx.box(
                        rx.box(rx.heading("Delivery address", size="3"),
                               rx.text("This address will be filled in at checkout. You can change it for any order.", class_name="muted"),
                               class_name="profile-section-heading"),
                        field("Address", rx.text_area(name="address", default_value=C.profile_address,
                                                        placeholder="Street, barangay, city, postal code", rows="3")),
                        class_name="profile-section"),
                    rx.box(rx.button("Save changes", rx.icon("check", size=17), type="submit", size="3"),
                           class_name="profile-actions"),
                    on_submit=C.save_profile, class_name="profile-form", key=C.profile_email),
                class_name="panel profile-panel"),
            class_name="profile-page"),
    ), "profile")


def order_card(order):
    current = rx.match(order["status"], ("Pending", 0), ("Confirmed", 1), ("Shipped", 2), ("Completed", 3), -1).to(int)
    progress_width = rx.match(current, (0, "0%"), (1, "33.333%"), (2, "66.667%"), (3, "100%"), "0%")
    steps = [
        rx.box(
            rx.box(rx.icon("check", size=14), class_name=rx.cond(
                current == index, "purchase-dot done current",
                rx.cond(current >= index, "purchase-dot done", "purchase-dot"))),
            rx.text(label),
            class_name=rx.cond(
                current == index, "purchase-step done current",
                rx.cond(current >= index, "purchase-step done", "purchase-step")),
        )
        for index, label in enumerate(["Pending", "Confirmed", "Shipped", "Completed"])
    ]
    progress = rx.box(
        rx.box(
            rx.box(rx.icon("package", size=17), rx.heading("Order progress", size="3")),
            rx.text(order["status"], class_name=rx.match(
                order["status"], ("Completed", "purchase-progress-current completed"),
                ("Cancelled", "purchase-progress-current cancelled"), "purchase-progress-current")),
            class_name="purchase-progress-heading",
        ),
        rx.cond(
            order["status"] != "Cancelled",
            rx.box(
                rx.box(rx.box(class_name="purchase-progress-fill", width=progress_width),
                       class_name="purchase-progress-rail"),
                *steps,
                class_name="purchase-progress",
            ),
            rx.callout("This order was cancelled. No delivery is scheduled.",
                       color_scheme="gray", size="1", margin_top="16px"),
        ),
        class_name="purchase-progress-panel",
    )
    header = rx.box(
        rx.box(
            rx.box(rx.icon("package", size=21), class_name="purchase-icon"),
            rx.box(rx.text(order["store_name"], class_name="purchase-store"),
                   rx.text("ORDER NUMBER", class_name="purchase-label"),
                   rx.heading(order["order_number"], size="4")),
            class_name="purchase-identity",
        ),
        rx.box(rx.text("PLACED ON", class_name="purchase-label"), rx.text(order["date"])),
        status_badge(order["status"]),
        rx.box(rx.text("ORDER TOTAL", class_name="purchase-label"),
               rx.text(order["total"], class_name="purchase-total")),
        class_name="purchase-header",
    )
    items = rx.box(
        rx.text("ITEMS IN THIS ORDER", class_name="purchase-label"),
        rx.foreach(order["items"], lambda item: rx.box(
            rx.icon("smartphone", size=18), rx.text(item), class_name="purchase-item")),
        class_name="purchase-items",
    )
    details = rx.box(
        rx.heading("Delivery & payment", size="3"),
        rx.box(rx.text("Recipient", class_name="purchase-label"), rx.text(order["recipient"])),
        rx.box(rx.text("Payment method", class_name="purchase-label"), rx.text(order["payment_method"])),
        rx.box(rx.text("Payment reference", class_name="purchase-label"), rx.text(order["payment_ref"])),
        class_name="purchase-details",
    )
    return rx.box(
        header,
        rx.box(rx.box(progress, items, class_name="purchase-main"), details, class_name="purchase-body"),
        class_name="purchase-card",
        key=order["id"],
    )


def orders_page():
    return shell(rx.fragment(
        page_heading("YOUR PURCHASES", "My orders", "Track your deliveries and review your order details.",
                     rx.link("Continue shopping", rx.icon("arrow_right", size=16), href="/shop", class_name="primary-link")),
        rx.cond(C.orders.length() > 0, rx.box(rx.text(C.orders.length(), " orders · Most recent first", class_name="purchase-count"),
                                             rx.foreach(C.orders, order_card), class_name="purchase-list"),
                empty_state("package", "No orders yet", "Your orders and receipts will appear here.", rx.link("Browse phones", href="/shop", class_name="primary-link"))),
        rx.dialog.root(rx.dialog.content(
            rx.box(rx.icon("check", size=30), class_name="success-icon"), rx.dialog.title("You're all set!"),
            rx.dialog.description("Your order is in. We'll keep its status updated here."),
            rx.text(C.receipt_number, class_name="receipt-number"),
            rx.dialog.close(rx.button("View my orders", size="3", width="100%")), class_name="receipt-dialog"),
            open=C.receipt_open, on_open_change=C.close_receipt),
    ), "orders")
