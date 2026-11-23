from pydantic import BaseModel, ConfigDict, model_validator
from datetime import time


class ScheduleResponse(BaseModel):
    day_of_week: int
    start_at: time
    end_at: time
    is_working_day: bool

    model_config = ConfigDict(from_attributes=True)


class ScheduleUpdateTime(BaseModel):
    start_at: time | None = None
    end_at: time | None = None


class ScheduleBulkUpdate(BaseModel):
    start_at: time
    end_at: time

    @model_validator(mode="after")
    def check_range(self):
        if self.start_at >= self.end_at:
            raise ValueError("Start time must be earlier than end time")
        return self