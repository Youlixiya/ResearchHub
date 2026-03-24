from pydantic import BaseModel, EmailStr, Field
from pydantic import model_validator


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    username: str | None = Field(default=None, min_length=1, max_length=255)
    full_name: str | None = Field(default=None, min_length=1, max_length=255)

    @model_validator(mode="after")
    def normalize_username(self) -> "RegisterRequest":
        value = (self.username or self.full_name or "").strip()
        if not value:
            raise ValueError("username is required")
        self.username = value
        self.full_name = value
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
