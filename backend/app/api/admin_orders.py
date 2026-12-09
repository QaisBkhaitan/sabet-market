import logging
from urllib.parse import quote
from fastapi.responses import Response
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from sqlalchemy import select
from sqlalchemy.orm import (
    Session,
    selectinload,
)

from app.api.admin_auth import (
    get_current_admin,
)

from app.db.database import get_db

from app.models.admin import Admin
from app.models.order import Order

from app.schemas.admin_order import (
    AdminOrderResponse,
    AdminOrderStatusUpdate,
)


router = APIRouter(
    prefix="/api/admin/orders",
    tags=["Admin Orders"],
)

logger = logging.getLogger(__name__)
# =========================
# GET ALL ORDERS
# =========================

@router.get(
    "",
    response_model=list[
        AdminOrderResponse
    ],
)
def admin_get_orders(
    db: Session = Depends(get_db),

    admin: Admin = Depends(
        get_current_admin
    ),
):
    orders = db.scalars(
        select(Order)
        .options(
            selectinload(
                Order.items
            )
        )
        .order_by(
            Order.id.desc()
        )
    ).all()

    return orders


# =========================
# UPDATE ORDER STATUS
# =========================

@router.patch(
    "/{order_id}/status",
    response_model=AdminOrderResponse,
)
def admin_update_order_status(
    order_id: int,

    data: AdminOrderStatusUpdate,

    db: Session = Depends(get_db),

    admin: Admin = Depends(
        get_current_admin
    ),
):
    order = db.scalar(
        select(Order)
        .options(
            selectinload(
                Order.items
            )
        )
        .where(
            Order.id == order_id
        )
    )


    if order is None:
        raise HTTPException(
            status_code=404,
            detail="الطلب غير موجود",
        )


    order.status = (
        data.status
    )


    db.commit()
    db.refresh(order)


    return order

# =========================
# DOWNLOAD ORDER INVOICE
# =========================

@router.get(
    "/{order_id}/invoice",
    response_class=Response,
    responses={
        200: {
            "content": {
                "application/pdf": {}
            },
            "description": "Order invoice PDF",
        },
        404: {
            "description": "Order not found",
        },
    },
)
def admin_download_order_invoice(
    order_id: int,

    db: Session = Depends(get_db),

    admin: Admin = Depends(
        get_current_admin
    ),
):
    order = db.scalar(
        select(Order)
        .options(
            selectinload(
                Order.items
            )
        )
        .where(
            Order.id == order_id
        )
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="الطلب غير موجود",
        )

    try:
        # Lazy import to isolate PDF dependencies
        # from existing application endpoints.
        from app.services.invoice_service import (
            generate_invoice_pdf,
            get_invoice_filename,
        )

        pdf_bytes = generate_invoice_pdf(order)

        filename = get_invoice_filename(order)

        encoded_filename = quote(
            filename,
            safe="",
        )

        content_disposition = (
            'attachment; '
            f'filename="invoice_{order_id}.pdf"; '
            f"filename*=UTF-8''{encoded_filename}"
        )

        return Response(
            content=pdf_bytes,

            media_type="application/pdf",

            headers={
                "Content-Disposition":
                    content_disposition,

                "Cache-Control":
                    "private, no-store",

                "X-Content-Type-Options":
                    "nosniff",
            },
        )

    except Exception:
        logger.exception(
            "Invoice generation failed for order ID %s",
            order_id,
        )

        raise HTTPException(
            status_code=500,
            detail="حدث خطأ أثناء إنشاء الفاتورة",
        )
