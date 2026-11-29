from typing import Literal
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    age: int = Field(default=30, ge=15, le=100)
    gender: Literal["woman", "man"] = "woman"
    city: str = Field(default="Jakarta", min_length=2, max_length=40)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ProfileUpdateIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    age: int = Field(ge=15, le=100)
    gender: Literal["woman", "man"]
    city: str = Field(min_length=2, max_length=40)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: EmailStr
    role: str
    age: int
    gender: str
    city: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
