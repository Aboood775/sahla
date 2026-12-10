"""Customer-facing texts for order/booking status changes, per dialect."""

from datetime import datetime

from app.models import BookingStatus, Dialect, OrderStatus

ORDER_TEXT: dict[OrderStatus, dict[Dialect, str]] = {
    OrderStatus.confirmed: {
        Dialect.eg: "طلبك رقم {ref} اتأكد ✅ وبنجهزهولك دلوقتي.",
        Dialect.sa: "تم تأكيد طلبك رقم {ref} ✅ ونجهزه لك الحين.",
        Dialect.en: "Your order {ref} is confirmed ✅ We're preparing it now.",
    },
    OrderStatus.preparing: {
        Dialect.eg: "طلبك رقم {ref} بيتجهز 👨‍🍳",
        Dialect.sa: "طلبك رقم {ref} قيد التجهيز 👨‍🍳",
        Dialect.en: "Your order {ref} is being prepared 👨‍🍳",
    },
    OrderStatus.delivered: {
        Dialect.eg: "طلبك رقم {ref} اتسلّم. بالهنا والشفا! 😋",
        Dialect.sa: "تم تسليم طلبك رقم {ref}. بالعافية! 😋",
        Dialect.en: "Your order {ref} has been delivered. Enjoy! 😋",
    },
    OrderStatus.cancelled: {
        Dialect.eg: "للأسف طلبك رقم {ref} اتلغى. لو محتاج أي حاجة ابعتلنا.",
        Dialect.sa: "نعتذر، تم إلغاء طلبك رقم {ref}. إذا احتجت شي راسلنا.",
        Dialect.en: "Sorry, your order {ref} was cancelled. Message us if you need anything.",
    },
}

BOOKING_TEXT: dict[BookingStatus, dict[Dialect, str]] = {
    BookingStatus.confirmed: {
        Dialect.eg: "موعدك ({service}) يوم {day} الساعة {time} اتأكد ✅",
        Dialect.sa: "تم تأكيد موعدك ({service}) يوم {day} الساعة {time} ✅",
        Dialect.en: "Your appointment ({service}) on {day} at {time} is confirmed ✅",
    },
    BookingStatus.cancelled: {
        Dialect.eg: "للأسف موعدك ({service}) يوم {day} الساعة {time} اتلغى. تحب نحجزلك ميعاد تاني؟",
        Dialect.sa: (
            "نعتذر، تم إلغاء موعدك ({service}) يوم {day} الساعة {time}. تبي نحجز لك موعد ثاني؟"
        ),
        Dialect.en: (
            "Sorry, your appointment ({service}) on {day} at {time} was cancelled. Want to rebook?"
        ),
    },
    BookingStatus.done: {
        Dialect.eg: "شكراً لزيارتك! نتمنالك الشفا 🙏",
        Dialect.sa: "شكراً لزيارتك! نتمنى لك الصحة والعافية 🙏",
        Dialect.en: "Thanks for visiting! Wishing you well 🙏",
    },
}


def order_text(status: OrderStatus, dialect: Dialect, order_id: object) -> str | None:
    template = ORDER_TEXT.get(status, {}).get(dialect)
    return template.format(ref=str(order_id)[:8]) if template else None


def booking_text(
    status: BookingStatus, dialect: Dialect, service: str, starts_at: datetime
) -> str | None:
    template = BOOKING_TEXT.get(status, {}).get(dialect)
    if not template:
        return None
    return template.format(
        service=service, day=starts_at.strftime("%Y-%m-%d"), time=starts_at.strftime("%H:%M")
    )
