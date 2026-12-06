from app.domain.hotel import Hotel


class HotelOffer:
    def __init__(
        self,
        offer_id: str,
        hotel: Hotel,
        room_type_id: str,
    ) -> None:
        self.offer_id = offer_id
        self.hotel = hotel
        self.room_type_id = room_type_id
