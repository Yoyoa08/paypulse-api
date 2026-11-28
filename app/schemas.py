from pydantic import BaseModel, EmailStr, Field
from decimal import Decimal
from datetime import datetime
from uuid import UUID
from app.models import OrderStatus, PaymentProvider


class OrderCreate(BaseModel):
    amount: Decimal = Field(..., gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    email: EmailStr
    provider: PaymentProvider = PaymentProvider.STRIPE


class OrderResponse(BaseModel):
    id: UUID
    provider: PaymentProvider
    provider_reference: str | None = None
    amount: Decimal
    currency: str
    status: OrderStatus
    customer_email: EmailStr
    created_at: datetime

    class Config:
        from_attributes = True