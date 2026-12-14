from datetime import date, datetime, timezone, timedelta, time

from app.core.config import settings
from app.repositories.appointment import AppointmentRepository
from app.repositories.schedule import ScheduleRepository


class ScheduleService:
    def __init__(self, appointment_repo: AppointmentRepository, schedule_repo: ScheduleRepository):
        self.appointment_repo = appointment_repo
        self.schedule_repo = schedule_repo


    async def get_available_time(self, duration_min: int, barber_id: int, target_data: date):
        salon_tz = timezone(timedelta(hours=3))
        salon_now = datetime.now(salon_tz)
        curr_date = salon_now.date()

        if target_data < curr_date:
            return []

        booked_dates = await self.appointment_repo.get_by_barber_and_date(barber_id, target_data)
        day_schedule = await self.schedule_repo.get_schedule_by_day(target_data.weekday())

        if not day_schedule or not day_schedule.is_working_day:
            return []

        slot_minutes = settings.SLOT_MINUTES
        step_minutes = settings.SLOT_STEP_MINUTES

        work_start_min = day_schedule.start_at.hour * 60 + day_schedule.start_at.minute
        work_end_min = day_schedule.end_at.hour * 60 + day_schedule.end_at.minute
        total_slots = (work_end_min - work_start_min) // slot_minutes

        bit_map = 0

        for app in booked_dates:
            if app.status.value == "cancelled":
                continue

            local_start = app.start_at.astimezone(salon_tz)
            local_end = app.end_at.astimezone(salon_tz)

            start_idx = (local_start.hour * 60 + local_start.minute - work_start_min) // slot_minutes
            end_idx = (local_end.hour * 60 + local_end.minute - work_start_min + slot_minutes - 1) // slot_minutes

            for idx in range(max(0, start_idx), min(total_slots, end_idx)):
                bit_map |= (1 << idx)

        available_slots = []
        slots_needed = duration_min // slot_minutes

        curr_time = salon_now.time()
        is_today = (curr_date == target_data)

        for slot_idx in range(total_slots - slots_needed + 1):
            if (slot_idx * slot_minutes) % step_minutes != 0:
                continue

            service_mask = 0

            for i in range(slots_needed):
                service_mask |= (1 << (slot_idx + i))

            if bit_map & service_mask != 0:
                continue

            total_minutes = work_start_min + slot_idx * slot_minutes

            hour = total_minutes // 60
            minute = total_minutes % 60

            if is_today and time(hour, minute) <= curr_time:
                continue

            time_str = f"{hour:02d}:{minute:02d}"
            available_slots.append(time_str)

        return available_slots
