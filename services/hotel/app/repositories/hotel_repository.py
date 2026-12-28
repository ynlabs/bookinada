from datetime import date

from app.domain.hotel import Hotel
from app.domain.hotel_offer import HotelOffer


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

        if inventory is None:
            self.inventory = {}
        else:
            self.inventory = inventory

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

    def get_availability(self, hotel_id: str, room_type_id: str) -> dict[date, int]:
        key = (hotel_id, room_type_id)
        availability = self.inventory.get(key, {})
        return availability.copy()
