from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Sequence
from datetime import datetime, timedelta, timezone, time, date

from app.schemas.appointment import AppointmentCreate
from app.models.appointments import Appointment, AppointmentStatus
from app.models.barbers import Barber

class AppointmentRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_appointment(self, appointment_in: AppointmentCreate, duration_min: int) -> Appointment | None:
        end_at = appointment_in.start_at + timedelta(minutes=duration_min)

        lock_query = select(Barber).filter(Barber.id == appointment_in.barber_id,).with_for_update()
        locked = await self.db.execute(lock_query)
        locked_barber = locked.scalar_one_or_none()

        if not locked_barber:
            return None
        
        overlap_query = select(Appointment).filter(
            Appointment.barber_id == appointment_in.barber_id,
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.start_at < end_at,
            Appointment.end_at > appointment_in.start_at
        )

        result = await self.db.execute(overlap_query)
        existing_appointment = result.scalars().first()

        if existing_appointment:
            return None

        new_appointment = Appointment(
            **appointment_in.model_dump(),
            end_at=end_at
        )

        self.db.add(new_appointment)
        await self.db.commit()

        return new_appointment

    async def get_appointment_by_id(self, appointment_id: int) -> Appointment | None:
        query = select(Appointment).filter(Appointment.id == appointment_id)
        result = await self.db.execute(query)
        appointment = result.scalar_one_or_none()

        return appointment

    async def get_appointments_by_tg_id(self, customer_tg_id: str) -> Sequence[Appointment]:
        query = select(Appointment).filter(Appointment.customer_tg_id == customer_tg_id)
        result = await self.db.execute(query)
        appointments = result.scalars().all()

        return appointments

    async def get_by_barber_and_date(self, barber_id: int, date: date) -> Sequence[Appointment]:
        salon_tz = timezone(timedelta(hours=3))

        day_start = datetime.combine(date, time.min, tzinfo=salon_tz)
        day_end = day_start + timedelta(days=1)
        
        query = (
            select(Appointment)
            .filter(Appointment.barber_id == barber_id)
            .filter(Appointment.start_at >= day_start)
            .filter(Appointment.start_at < day_end)
            .order_by(Appointment.start_at.asc())       
        )

        result = await self.db.execute(query)
        appointments = result.scalars().all()

        return appointments

    async def get_all_by_date(self, date: date) -> Sequence[Appointment]:
        salon_tz = timezone(timedelta(hours=3))
        
        day_start = datetime.combine(date, time.min, tzinfo=salon_tz)
        day_end = day_start + timedelta(days=1)
            
        query = (
            select(Appointment)
            .filter(Appointment.start_at >= day_start)
            .filter(Appointment.start_at < day_end)
            .order_by(Appointment.start_at.asc())
        )

        result = await self.db.execute(query)
        appointments = result.scalars().all()

        return appointments


    async def update_appointments_status(self) -> Sequence[Appointment]:
        curr_time = datetime.now(timezone(timedelta(hours=3)))

        query = (
            update(Appointment)
            .filter(
                Appointment.status.in_([AppointmentStatus.CONFIRMED, AppointmentStatus.PENDING]),
                Appointment.end_at < curr_time,
            )
            .values(status=AppointmentStatus.COMPLETED)
            .returning(Appointment)
        )
        result = await self.db.execute(query)
        appointments = result.scalars().all()

        await self.db.commit()

        return appointments
