import re

from pydantic import BaseModel, Field, ConfigDict, field_validator


class BarberCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=50)
    phone: str = Field(..., min_length=10, max_length=20)
    tg_id: str 
    is_active: bool = Field(True)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        if not re.match(r"^\+?\d{9,15}$", v):
            raise ValueError("Invalid phone format")
        return v


class BarberResponse(BaseModel):
    id: int
    name: str
    tg_id: str
    phone: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)