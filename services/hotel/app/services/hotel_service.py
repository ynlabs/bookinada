from app.domain.hotel import Hotel
from app.repositories.hotel_repository import HotelRepository
from app.domain.hotel_offer import HotelOffer
from datetime import date, timedelta


# 用户想完成的事情，并执行其中的业务规则
class HotelService:
    def __init__(self, repository: HotelRepository) -> None:
        self.repository = repository

    def search_hotels(self, destination: str) -> list[Hotel]:
        destination = destination.strip()

        if not destination:
            raise ValueError("destination must not be blank")

        return self.repository.find_by_destination(destination)

    def is_available_for_stay(
        self, availability: dict[date, int], check_in: date, check_out: date
    ) -> bool:

        if check_out <= check_in:
            raise ValueError("check_out must be after check_in")

        night = check_in

        while night < check_out:
            if availability.get(night, 0) < 1:
                return False

            night = night + timedelta(days=1)

        return True

    def search_offers(
        self, destination: str, check_in: date, check_out: date
    ) -> list[HotelOffer]:

        destination = destination.strip()

        if not destination:
            raise ValueError("destination must not be blank")

        if check_out <= check_in:
            raise ValueError("check_out must be after check_in")

        offers = self.repository.find_offers_by_destination(destination)

        matches = []

        for offer in offers:
            availability = self.repository.get_availability(
                offer.hotel.hotel_id, offer.room_type_id
            )

            if self.is_available_for_stay(availability, check_in, check_out):
                matches.append(offer)

        return matches
