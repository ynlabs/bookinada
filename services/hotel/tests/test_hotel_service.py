from app.domain.hotel import Hotel
from app.repositories.hotel_repository import HotelRepository
from app.services.hotel_service import HotelService
from app.domain.hotel_offer import HotelOffer

import pytest
from datetime import date


def test_search_hotels_filters_by_destination():
    # 准备：仓库中有两个城市的酒店
    munich_hotel = Hotel("H001", "Isar Hotel", "Munich")
    berlin_hotel = Hotel("H002", "Marriott Hotel", "Berlin")

    repository = HotelRepository([munich_hotel, berlin_hotel])
    service = HotelService(repository)

    result = service.search_hotels("Munich")

    assert result == [munich_hotel]


def test_search_hotels_returns_empty_when_no_match():

    munich_hotel = Hotel("H001", "Isar Hotel", "Munich")

    repository = HotelRepository([munich_hotel])
    service = HotelService(repository)

    result = service.search_hotels("Berlin")

    assert result == []


def test_search_hotels_rejects_blank_destination():
    repository = HotelRepository([])
    service = HotelService(repository)

    with pytest.raises(ValueError):
        service.search_hotels("   ")


def test_stay_excludes_checkout_night():
    service = HotelService(HotelRepository([]))
    availability = {
        date(2026, 12, 10): 2,
        date(2026, 12, 11): 0,
    }

    result = service.is_available_for_stay(
        availability, date(2026, 12, 10), date(2026, 12, 11)
    )

    assert result is True


def test_stay_is_unavailable_when_one_night_is_full():
    service = HotelService(HotelRepository([]))
    availability = {
        date(2026, 12, 10): 2,
        date(2026, 12, 11): 0,
    }

    result = service.is_available_for_stay(
        availability,
        date(2026, 12, 10),
        date(2026, 12, 12),
    )

    assert result is False


def test_search_offers_returns_only_available_options():
    hotel = Hotel("H001", "Isar Hotel", "Munich")

    standard = HotelOffer("O001", hotel, "standard")
    deluxe = HotelOffer("O002", hotel, "deluxe")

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

    service = HotelService(repository)

    result = service.search_offers(
        "Munich",
        date(2026, 12, 10),
        date(2026, 12, 12),
    )

    assert result == [deluxe]
