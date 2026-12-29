from datetime import date, timedelta
from uuid import uuid4

from app.domain.errors import AccommodationUnavailableError, OfferNotFoundError
from app.domain.hotel import Hotel
from app.domain.hotel_offer import HotelOffer
from app.domain.reservation import Reservation
from app.repositories.hotel_repository import HotelRepository


# 根据业务规则筛选数据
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

    def get_offer_details(
        self,
        offer_id: str,
        check_in: date,
        check_out: date,
    ) -> tuple[HotelOffer, bool]:
        if not offer_id.strip():
            raise ValueError("offer_id must not be blank")

        if check_out <= check_in:
            raise ValueError("check_out must be after check_in")

        offer = self.repository.find_offer_by_id(offer_id)

        if offer is None:
            raise OfferNotFoundError("offer not found")

        availability = self.repository.get_availability(
            offer.hotel.hotel_id,
            offer.room_type_id,
        )

        available_for_stay = self.is_available_for_stay(
            availability,
            check_in,
            check_out,
        )

        return offer, available_for_stay

    def create_reservation(
        self,
        traveller_id: str,
        offer_id: str,
        check_in: date,
        check_out: date,
    ) -> Reservation:
        if not traveller_id.strip():
            raise ValueError("traveller_id must not be blank")

        # 从重新检查库存到保存预订，全程持有同一把锁。
        # 否则两个请求可能同时看见“还剩一间房”，然后都预订成功。
        with self.repository.lock:
            offer, available = self.get_offer_details(
                offer_id, check_in, check_out
            )
            if not available:
                raise AccommodationUnavailableError(
                    "no room available for every night of the requested stay"
                )

            reservation = Reservation(
                reservation_id=str(uuid4()),
                traveller_id=traveller_id,
                offer_id=offer.offer_id,
                check_in=check_in,
                check_out=check_out,
            )

            # get_availability 返回副本；这里还没有修改仓库。
            availability = self.repository.get_availability(
                offer.hotel.hotel_id, offer.room_type_id
            )
            night = check_in
            while night < check_out:
                availability[night] -= 1
                night += timedelta(days=1)

            # 每晚都符合条件后，一起保存预订和新库存。
            self.repository.save_reservation(
                reservation,
                offer.hotel.hotel_id,
                offer.room_type_id,
                availability,
            )
            return reservation
