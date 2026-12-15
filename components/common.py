"""Shared visual primitives for both portals."""
import reflex as rx


def product_image(url, alt, class_name="product-image"):
    source = rx.cond(
        url.startswith("/product_images/"),
        rx.get_upload_url(url.replace("/product_images/", "")),
        rx.cond(url != "", url, "/phone-placeholder.svg"),
    )
    # Handle failed external URLs in the browser without a server round trip.
    fallback = rx.Var(_js_expr="(event) => { const img = event.currentTarget; if (img.getAttribute('src') !== '/phone-placeholder.svg') img.src = '/phone-placeholder.svg'; }")
    return rx.image(src=source, alt=alt, class_name=class_name, loading="lazy", custom_attrs={"onError": fallback})


def field(label, control):
    # A wrapping label provides an accessible name without placeholder-only forms.
    return rx.el.label(rx.text(label, class_name="field-label"), control, class_name="form-field")


def empty_state(icon, title, description, action=None):
    return rx.vstack(
        rx.box(rx.icon(icon, size=28), class_name="empty-icon"),
        rx.heading(title, size="5"), rx.text(description, class_name="muted"),
        action if action is not None else rx.fragment(),
        class_name="empty-state", align="center", spacing="3",
    )


def page_heading(eyebrow, title, description, actions=None):
    return rx.flex(
        rx.box(rx.text(eyebrow, class_name="eyebrow"), rx.heading(title, class_name="page-title"), rx.text(description, class_name="muted")),
        actions if actions is not None else rx.fragment(),
        class_name="page-heading",
    )


def status_badge(status):
    return rx.badge(status, color_scheme=rx.match(status, ("Completed", "green"), ("Cancelled", "red"), ("Shipped", "violet"), ("Confirmed", "blue"), "amber"), variant="soft", radius="full")
