from pydantic import BaseModel, Field, ConfigDict, field_validator


class ServiceCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    price: int = Field(..., gt=0)
    duration_min: int = Field(..., gt=0)
    is_active: bool = Field(True)

    @field_validator("duration_min")
    @classmethod
    def check_multiple_of_30(cls, v: int) -> int:
        if v % 30 != 0:
            raise ValueError("Duration must be a multiple of 30 minutes")

        return v
    

class ServiceResponse(BaseModel):
    id: int
    title: str
    price: int
    duration_min: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)