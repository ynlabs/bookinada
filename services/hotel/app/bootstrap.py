from datetime import date

from app.domain.hotel import Hotel
from app.domain.hotel_offer import HotelOffer
from app.repositories.hotel_repository import HotelRepository
from app.services.hotel_service import HotelService


def create_demo_service() -> HotelService:
    # 创建酒店
    hotel = Hotel("H001", "Isar Hotel", "Munich")

    # 创建这家酒店的两个预订选项
    standard = HotelOffer("O001", hotel, "standard")
    deluxe = HotelOffer("O002", hotel, "deluxe")

    # 创建仓库，放入酒店、选项和库存
    repository = HotelRepository(
        hotels=[hotel],
        offers=[standard, deluxe],
        inventory={
            ("H001", "standard"): {
                date(2026, 12, 10): 2,
                date(2026, 12, 11): 0,
            },
            ("H001", "deluxe"): {
                date(2026, 12, 10): 1,
                date(2026, 12, 11): 1,
            },
        },
    )

    # 创建业务服务，让它使用这个仓库
    service = HotelService(repository)

    # 把准备好的服务交给调用方
    return service
