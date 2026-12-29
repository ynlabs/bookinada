from datetime import date

from app.domain.hotel import Hotel
from app.domain.hotel_offer import HotelOffer
from app.repositories.hotel_repository import HotelRepository


def test_repository_finds_city_offers_and_room_inventory():
    munich = Hotel("H001", "Isar Hotel", "Munich")
    berlin = Hotel("H002", "Marriott Hotel", "Berlin")

    standard = HotelOffer("O001", munich, "standard")
    deluxe = HotelOffer("O002", munich, "deluxe")
    berlin_standard = HotelOffer("O003", berlin, "standard")

    night = date(2026, 12, 10)
    repository = HotelRepository(
        hotels=[munich, berlin],
        offers=[standard, deluxe, berlin_standard],
        inventory={
            ("H001", "standard"): {night: 2},
            ("H001", "deluxe"): {night: 1},
            ("H002", "standard"): {night: 5},
        },
    )

    assert repository.find_offers_by_destination("Munich") == [standard, deluxe]

    assert repository.get_availability("H001", "standard") == {night: 2}
    assert repository.get_availability("H001", "deluxe") == {night: 1}
    assert repository.get_availability("H002", "standard") == {night: 5}


def test_find_offer_by_id_returns_matching_offer():
    hotel = Hotel("H001", "Isar Hotel", "Munich")
    standard = HotelOffer("O001", hotel, "standard")
    deluxe = HotelOffer("O002", hotel, "deluxe")

    repository = HotelRepository(
        hotels=[hotel],
        offers=[standard, deluxe],
    )

    result = repository.find_offer_by_id("O002")

    assert result is deluxe


def test_find_offer_by_id_returns_none_when_not_found():
    hotel = Hotel("H001", "Isar Hotel", "Munich")
    standard = HotelOffer("O001", hotel, "standard")

    repository = HotelRepository(
        hotels=[hotel],
        offers=[standard],
    )

    result = repository.find_offer_by_id("O999")

    assert result is None
