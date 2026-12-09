
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import re

from jinja2 import (
    Environment,
    FileSystemLoader,
    StrictUndefined,
    select_autoescape,
)

from weasyprint import HTML
from weasyprint.text.fonts import FontConfiguration


# ==========================================
# Invoice Configuration
# ==========================================

APP_DIR = Path(__file__).resolve().parent.parent

TEMPLATES_DIR = APP_DIR / "templates"

INVOICE_TEMPLATE = "invoice.html"

# Applied ONLY to PDF invoices.
INVOICE_DELIVERY_FEE = Decimal("70.00")

MONEY_PRECISION = Decimal("0.01")


# ==========================================
# Jinja2 Configuration
# ==========================================

template_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
    undefined=StrictUndefined,
)


# ==========================================
# Money Helpers
# ==========================================

def to_decimal(value) -> Decimal:
    amount = Decimal(str(value))

    if not amount.is_finite():
        raise ValueError("Invalid monetary amount")

    return amount.quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP,
    )


def format_money(value) -> str:
    return f"{to_decimal(value):.2f}".rstrip("0").rstrip(".")


# ==========================================
# Prepare Invoice Data
# ==========================================

def build_invoice_context(order) -> dict:

    invoice_items = []

    subtotal = Decimal("0.00")

    for item in order.items:

        quantity = int(item.quantity)

        unit_price = to_decimal(item.unit_price)

        if quantity <= 0:
            raise ValueError("Invalid item quantity")

        if unit_price < 0:
            raise ValueError("Invalid item price")

        line_total = to_decimal(
            unit_price * quantity
        )

        subtotal += line_total

        invoice_items.append({
            "product_name": item.product_name,
            "quantity": quantity,
            "unit_price": format_money(unit_price),
            "line_total": format_money(line_total),
        })

    if not invoice_items:
        raise ValueError("Cannot generate an empty invoice")

    subtotal = to_decimal(subtotal)

    delivery_fee = INVOICE_DELIVERY_FEE

    grand_total = to_decimal(
        subtotal + delivery_fee
    )

    order_date = (
        order.created_at.strftime("%d/%m/%Y")
        if order.created_at
        else "—"
    )

    return {
        "order_number": order.order_number,
        "customer_name": order.customer_name,
        "phone": order.phone,
        "whatsapp": order.whatsapp,
        "city": order.city,
        "address": order.address,
        "notes": order.notes,
        "order_date": order_date,

        "items": invoice_items,

        "subtotal": format_money(subtotal),
        "delivery_fee": format_money(delivery_fee),
        "grand_total": format_money(grand_total),
    }


# ==========================================
# Generate PDF
# ==========================================

def generate_invoice_pdf(order) -> bytes:

    context = build_invoice_context(order)

    template = template_env.get_template(
        INVOICE_TEMPLATE
    )

    rendered_html = template.render(**context)

    font_config = FontConfiguration()

    pdf_bytes = HTML(
        string=rendered_html,
        base_url=TEMPLATES_DIR.as_uri() + "/",
    ).write_pdf(
        font_config=font_config,
    )

    return pdf_bytes


# ==========================================
# Safe Invoice Filename
# ==========================================

def sanitize_filename(value: str) -> str:

    value = str(value or "").strip()

    value = re.sub(
        r'[<>:"/\\|?*\x00-\x1f\x7f]',
        "_",
        value,
    )

    value = re.sub(r"\s+", "_", value)

    value = value.strip("._ ")

    return value[:80] or "unknown"


def get_invoice_filename(order) -> str:

    customer_name = sanitize_filename(
        order.customer_name
    )

    order_number = sanitize_filename(
        order.order_number
    )

    return (
        f"فاتورة_{customer_name}_{order_number}.pdf"
    )
