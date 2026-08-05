"""
Input validators shared across services.
"""

from app.config import settings


class ValidationError(ValueError):
    """Raised when a purchase amount fails validation."""
    pass


def validate_purchase_amount(amount: float) -> None:
    """
    Raise ValidationError with a user-friendly message if the amount
    is outside acceptable bounds.
    """
    if amount is None or amount != amount:  # None or NaN
        raise ValidationError("Amount must be a valid number.")

    if amount <= 0:
        raise ValidationError("Amount must be greater than zero.")

    if amount < settings.min_purchase_amount:
        raise ValidationError(
            f"Minimum purchase amount is ₹{settings.min_purchase_amount:.2f}."
        )

    if amount > settings.max_purchase_amount:
        raise ValidationError(
            f"Amount ₹{amount:,.2f} exceeds the maximum allowed "
            f"₹{settings.max_purchase_amount:,.2f}."
        )
