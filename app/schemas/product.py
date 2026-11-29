from pydantic import BaseModel, Field, ConfigDict


class ProductIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = ""
    category: str
    price: int = Field(gt=0)
    stock: int = Field(ge=0)
    image_url: str = ""


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str
    category: str
    price: int
    stock: int
    image_url: str
    is_active: bool
