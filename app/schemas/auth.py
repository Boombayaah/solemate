from typing import Literal, Self
from pydantic import BaseModel, EmailStr, Field, ConfigDict, model_validator


def _validate_password_confirmation(password: str, confirmation: str) -> None:
    if password != confirmation:
        raise ValueError("Kata sandi dan konfirmasi kata sandi tidak sama")


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    confirm_password: str = Field(min_length=10, max_length=128)
    age: int = Field(ge=15, le=100)
    gender: Literal["woman", "man"]
    city: str = Field(default="Jakarta", min_length=2, max_length=40)

    @model_validator(mode="after")
    def passwords_match(self) -> Self:
        _validate_password_confirmation(self.password, self.confirm_password)
        return self


class PasswordChangeIn(BaseModel):
    password: str = Field(min_length=10, max_length=128)
    confirm_password: str = Field(min_length=10, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self) -> Self:
        _validate_password_confirmation(self.password, self.confirm_password)
        return self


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
