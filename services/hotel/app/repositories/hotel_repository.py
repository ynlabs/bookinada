from datetime import date
from threading import RLock

from app.domain.hotel import Hotel
from app.domain.hotel_offer import HotelOffer
from app.domain.reservation import Reservation


# 如何管理和查询数据的代码
class HotelRepository:
    def __init__(
        self,
        hotels: list[Hotel],
        offers: list[HotelOffer] | None = None,
        inventory: dict[tuple[str, str], dict[date, int]] | None = None,
    ) -> None:
        self.hotels = hotels

        if offers is None:
            self.offers = []
        else:
            self.offers = offers

        # 复制每日库存，避免外部修改传入的字典时影响仓库。
        self.inventory: dict[tuple[str, str], dict[date, int]] = {}
        if inventory is not None:
            for key, availability in inventory.items():
                self.inventory[key] = availability.copy()

        self.reservations: dict[str, Reservation] = {}

        # 共享这个仓库的 Service 也共享同一把锁。
        # RLock 允许同一个线程在 Service 和 Repository 中重复进入。
        self.lock = RLock()

    def find_by_destination(self, destination: str) -> list[Hotel]:
        matches = []

        for hotel in self.hotels:
            if hotel.destination == destination:
                matches.append(hotel)
        return matches

    def find_offers_by_destination(self, destination: str) -> list[HotelOffer]:
        matches = []

        for offer in self.offers:
            if offer.hotel.destination == destination:
                matches.append(offer)

        return matches

    def find_offer_by_id(self, offer_id: str) -> HotelOffer | None:
        for offer in self.offers:
            if offer.offer_id == offer_id:
                return offer

        return None

    def get_availability(self, hotel_id: str, room_type_id: str) -> dict[date, int]:
        with self.lock:
            key = (hotel_id, room_type_id)
            availability = self.inventory.get(key, {})
            return availability.copy()

    def save_reservation(
        self,
        reservation: Reservation,
        hotel_id: str,
        room_type_id: str,
        availability: dict[date, int],
    ) -> None:
        """保存预订和扣减后的库存；Service 必须在同一把锁内先检查库存。"""
        with self.lock:
            if reservation.reservation_id in self.reservations:
                raise ValueError("reservation_id already exists")

            # 先准备好两份新数据，准备期间出错不会改变当前仓库。
            updated_inventory = self.inventory.copy()
            updated_inventory[(hotel_id, room_type_id)] = availability.copy()
            updated_reservations = self.reservations.copy()
            updated_reservations[reservation.reservation_id] = reservation

            # 读写都经过同一把锁，其他请求不会看到更新一半的数据。
            self.inventory = updated_inventory
            self.reservations = updated_reservations

    def find_reservation_by_id(self, reservation_id: str) -> Reservation | None:
        with self.lock:
            return self.reservations.get(reservation_id)
