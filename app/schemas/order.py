from pydantic import BaseModel, Field


class CheckoutItem(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=20)


class CheckoutIn(BaseModel):
    items: list[CheckoutItem] = Field(min_length=1)
    shipping_address: str = Field(min_length=10, max_length=500)


class StatusIn(BaseModel):
    status: str
    tracking_number: str = ""
