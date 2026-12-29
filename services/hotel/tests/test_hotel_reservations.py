from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import date
from threading import Barrier

import pytest

from app.domain.errors import AccommodationUnavailableError, OfferNotFoundError
from app.domain.hotel_offer import HotelOffer
from app.services.hotel_service import HotelService


CHECK_IN = date(2026, 12, 10)
CHECK_OUT = date(2026, 12, 12)


def test_reservation_is_saved_and_consumes_each_occupied_night(hotel_service):
    reservation = hotel_service.create_reservation(
        "traveller-001", "O002", CHECK_IN, CHECK_OUT
    )
    repository = hotel_service.repository

    assert reservation.traveller_id == "traveller-001"
    assert reservation.offer_id == "O002"
    assert reservation.check_in == CHECK_IN
    assert reservation.check_out == CHECK_OUT
    assert reservation.status == "confirmed"
    assert repository.find_reservation_by_id(reservation.reservation_id) is reservation
    assert repository.get_availability("H001", "deluxe") == {
        CHECK_IN: 0,
        date(2026, 12, 11): 0,
    }
    assert hotel_service.search_offers("Munich", CHECK_IN, CHECK_OUT) == []
    _, available = hotel_service.get_offer_details("O002", CHECK_IN, CHECK_OUT)
    assert available is False


def test_checkout_night_and_other_room_types_are_not_consumed(hotel_service):
    hotel_service.create_reservation(
        "traveller-001", "O002", CHECK_IN, date(2026, 12, 11)
    )

    assert hotel_service.repository.get_availability("H001", "deluxe") == {
        CHECK_IN: 0,
        date(2026, 12, 11): 1,
    }
    assert hotel_service.repository.get_availability("H001", "standard") == {
        CHECK_IN: 2,
        date(2026, 12, 11): 0,
    }


@pytest.mark.parametrize(
    "offer_id, check_out",
    [
        ("O001", CHECK_OUT),  # 第一天有房、第二天满房，第一天也不能扣库存。
        ("O002", date(2026, 12, 13)),  # 缺少最后一晚库存。
    ],
)
def test_unavailable_stay_leaves_no_partial_changes(
    hotel_service, offer_id, check_out
):
    before = deepcopy(hotel_service.repository.inventory)

    with pytest.raises(AccommodationUnavailableError):
        hotel_service.create_reservation(
            "traveller-001", offer_id, CHECK_IN, check_out
        )

    assert hotel_service.repository.inventory == before
    assert hotel_service.repository.reservations == {}


@pytest.mark.parametrize(
    "traveller_id, offer_id, check_out, expected_error",
    [
        ("", "O002", CHECK_OUT, ValueError),
        ("   ", "O002", CHECK_OUT, ValueError),
        ("traveller-001", "   ", CHECK_OUT, ValueError),
        ("traveller-001", "O999", CHECK_OUT, OfferNotFoundError),
        ("traveller-001", "O002", CHECK_IN, ValueError),
        ("traveller-001", "O002", date(2026, 12, 9), ValueError),
    ],
)
def test_rejected_reservation_does_not_change_storage(
    hotel_service, traveller_id, offer_id, check_out, expected_error
):
    before = deepcopy(hotel_service.repository.inventory)

    with pytest.raises(expected_error):
        hotel_service.create_reservation(
            traveller_id, offer_id, CHECK_IN, check_out
        )

    assert hotel_service.repository.inventory == before
    assert hotel_service.repository.reservations == {}


def test_storage_failure_does_not_consume_inventory(hotel_service, monkeypatch):
    before = deepcopy(hotel_service.repository.inventory)

    def fail_to_save(*args):
        raise RuntimeError("simulated storage failure")

    monkeypatch.setattr(hotel_service.repository, "save_reservation", fail_to_save)

    with pytest.raises(RuntimeError, match="simulated storage failure"):
        hotel_service.create_reservation(
            "traveller-001", "O002", CHECK_IN, CHECK_OUT
        )

    assert hotel_service.repository.inventory == before
    assert hotel_service.repository.reservations == {}


def test_ten_requests_competing_for_one_room_create_one_reservation(hotel_service):
    repository = hotel_service.repository
    # 两个选项引用同一家酒店的同一房型，必须共享库存。
    hotel = repository.find_offer_by_id("O002").hotel
    repository.offers.append(HotelOffer("O003", hotel, "deluxe"))
    services = [hotel_service, HotelService(repository)]
    start = Barrier(10)

    def reserve(index):
        start.wait(timeout=5)
        service = services[index % 2]
        offer_id = "O002" if index % 2 == 0 else "O003"
        try:
            return service.create_reservation(
                f"traveller-{index}", offer_id, CHECK_IN, CHECK_OUT
            )
        except AccommodationUnavailableError:
            return None

    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(reserve, range(10)))

    successful = [result for result in results if result is not None]
    assert len(successful) == 1
    assert results.count(None) == 9
    assert len(repository.reservations) == 1
    assert repository.get_availability("H001", "deluxe") == {
        CHECK_IN: 0,
        date(2026, 12, 11): 0,
    }
