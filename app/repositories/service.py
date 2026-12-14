from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Sequence

from app.schemas.service import ServiceCreate
from app.models.services import Service


class ServiceRepository:
    def __init__(self, db: AsyncSession):
        self.db = db


    async def create_service(self, service_in: ServiceCreate) -> Service:
        new_service = Service(**service_in.model_dump())

        self.db.add(new_service)
        await self.db.commit()

        return new_service

    async def get_all_services(self) -> Sequence[Service]:
        query = select(Service)
        result = await self.db.execute(query)
        services = result.scalars().all()

        return services

    async def get_all_active_services(self) -> Sequence[Service]:
         query = select(Service).filter(Service.is_active == True)
         result = await self.db.execute(query)
         services = result.scalars().all()

         return services  

    async def get_service_by_id(self, service_id: int) -> Service | None:
            query = select(Service).filter(Service.id == service_id)
            result = await self.db.execute(query)
            service = result.scalar_one_or_none()
    
            return service

    async def get_service_by_title(self, service_title: str) -> Service | None:
        query = select(Service).filter(Service.title == service_title)
        result = await self.db.execute(query)
        service = result.scalar_one_or_none()

        return service 

    async def update_service_price(self, service_id: int, new_price: int) -> Service |None:
        service = await self.get_service_by_id(service_id)

        if not service:
             return None

        service.price = new_price
        await self.db.commit()
        
        return service

    async def update_service_duration(self, service_id: int, new_duration: int) -> Service | None:
        service = await self.get_service_by_id(service_id)

        if not service:
            return None

        service.duration_min = new_duration
        await self.db.commit()

        return service

    async def toggle_active_service(self, service_id: int) -> Service | None:
        service = await self.get_service_by_id(service_id)

        if not service:
                return None

        service.is_active = not service.is_active
        await self.db.commit()
        
        return service
