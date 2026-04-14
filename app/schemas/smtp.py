from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class UserSmtpCreate(BaseModel):
    label: str = Field(default="Default", max_length=128)
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(default=587, ge=1, le=65535)
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=512)
    use_tls: bool = True
    from_email: EmailStr
    from_name: str | None = Field(default=None, max_length=255)
    is_active: bool = True


class UserSmtpOut(BaseModel):
    id: int
    label: str
    host: str
    port: int
    username: str
    use_tls: bool
    from_email: EmailStr
    from_name: str | None
    is_active: bool
    created_at: datetime
    password_set: bool = True

    model_config = {"from_attributes": True}
