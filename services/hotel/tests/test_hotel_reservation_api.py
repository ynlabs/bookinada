from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import date
from threading import Barrier
from uuid import UUID

import pytest


VALID_BODY = {
    "travellerId": "traveller-001",
    "offerId": "O002",
    "checkIn": "2026-12-10",
    "checkOut": "2026-12-12",
}
SEARCH_PARAMS = {
    "destination": "Munich",
    "checkIn": "2026-12-10",
    "checkOut": "2026-12-12",
}


def test_ten_concurrent_booking_requests_return_one_created_and_nine_conflicts(
    hotel_client, hotel_service
):
    # 十个客户端同时请求最后一间房，覆盖 HTTP 校验、Service 和错误响应。
    start = Barrier(10)
    repository = hotel_service.repository
    other_inventory = repository.get_availability("H001", "standard")

    def book(index):
        start.wait(timeout=10)
        return hotel_client.post(
            "/hotel-reservations",
            json=dict(VALID_BODY, travellerId=f"traveller-{index}"),
        )

    with ThreadPoolExecutor(max_workers=10) as executor:
        responses = list(executor.map(book, range(10)))

    assert sorted(response.status_code for response in responses) == [201] + [409] * 9
    winner = next(response.json() for response in responses if response.status_code == 201)
    assert winner["status"] == "confirmed"
    assert winner["offerId"] == VALID_BODY["offerId"]
    assert len(repository.reservations) == 1
    saved = repository.find_reservation_by_id(winner["reservationId"])
    assert saved is not None
    assert saved.traveller_id == winner["travellerId"]
    assert saved.offer_id == winner["offerId"]
    assert repository.get_availability("H001", "deluxe") == {
        date(2026, 12, 10): 0,
        date(2026, 12, 11): 0,
    }
    assert repository.get_availability("H001", "standard") == other_inventory
    for response in responses:
        if response.status_code == 409:
            assert response.json()["error"]["code"] == "ACCOMMODATION_UNAVAILABLE"
            assert response.json()["error"]["message"]


def test_search_details_booking_and_sold_out_flow(hotel_client, hotel_service):
    initial_inventory = deepcopy(hotel_service.repository.inventory)
    before = hotel_client.get("/hotel-offers", params=SEARCH_PARAMS)
    assert before.status_code == 200
    assert [offer["offerId"] for offer in before.json()["offers"]] == ["O002"]
    before_details = hotel_client.get("/hotel-offers/O002", params=SEARCH_PARAMS)
    assert before_details.status_code == 200
    assert before_details.json()["availableForStay"] is True
    assert hotel_service.repository.inventory == initial_inventory
    assert hotel_service.repository.reservations == {}

    response = hotel_client.post("/hotel-reservations", json=VALID_BODY)
    assert response.status_code == 201
    body = response.json()
    assert str(UUID(body["reservationId"])) == body["reservationId"]
    assert body == {
        "reservationId": body["reservationId"],
        **VALID_BODY,
        "status": "confirmed",
    }
    assert hotel_service.repository.find_reservation_by_id(body["reservationId"])

    search = hotel_client.get("/hotel-offers", params=SEARCH_PARAMS)
    assert search.status_code == 200
    assert search.json() == {"offers": []}
    details = hotel_client.get("/hotel-offers/O002", params=SEARCH_PARAMS)
    assert details.status_code == 200
    assert details.json()["availableForStay"] is False

    again = hotel_client.post("/hotel-reservations", json=VALID_BODY)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "ACCOMMODATION_UNAVAILABLE"
    assert len(hotel_service.repository.reservations) == 1


def test_two_available_rooms_create_distinct_reservations(hotel_client, hotel_service):
    body = dict(VALID_BODY, offerId="O001", checkOut="2026-12-11")
    first = hotel_client.post("/hotel-reservations", json=body)
    second = hotel_client.post("/hotel-reservations", json=body)
    third = hotel_client.post("/hotel-reservations", json=body)

    assert first.status_code == second.status_code == 201
    assert first.json()["reservationId"] != second.json()["reservationId"]
    assert third.status_code == 409
    assert len(hotel_service.repository.reservations) == 2
    assert hotel_service.repository.get_availability("H001", "standard") == {
        date(2026, 12, 10): 0,
        date(2026, 12, 11): 0,
    }


@pytest.mark.parametrize("missing", list(VALID_BODY))
def test_required_reservation_fields(hotel_client, hotel_service, missing):
    body = VALID_BODY.copy()
    del body[missing]
    before = deepcopy(hotel_service.repository.inventory)

    response = hotel_client.post("/hotel-reservations", json=body)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_RESERVATION_REQUEST"
    assert hotel_service.repository.inventory == before
    assert hotel_service.repository.reservations == {}


@pytest.mark.parametrize(
    "changes",
    [
        {"travellerId": ""},
        {"travellerId": "   "},
        {"travellerId": 123},
        {"offerId": "   "},
        {"offerId": None},
        {"checkIn": "abc"},
        {"checkIn": "2026-02-30"},
        {"checkIn": "2026-12-10T00:00:00"},
        {"checkIn": "20261210"},
        {"checkIn": "2026-W50-4"},
        {"checkIn": 1796860800},
        {"checkIn": None},
        {"checkOut": "2026-12-10"},
        {"checkOut": "2026-12-09"},
        {"rooms": 2},
    ],
)
def test_invalid_reservation_fields_leave_storage_unchanged(
    hotel_client, hotel_service, changes
):
    before = deepcopy(hotel_service.repository.inventory)
    response = hotel_client.post(
        "/hotel-reservations", json=dict(VALID_BODY, **changes)
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_RESERVATION_REQUEST"
    assert hotel_service.repository.inventory == before
    assert hotel_service.repository.reservations == {}


@pytest.mark.parametrize("content", ["", "{", "null", "[]"])
def test_missing_or_malformed_json(hotel_client, content):
    response = hotel_client.post(
        "/hotel-reservations",
        content=content,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_RESERVATION_REQUEST"


@pytest.mark.parametrize(
    "offer_id, status_code, error_code",
    [
        ("O999", 404, "OFFER_NOT_FOUND"),
        ("O001", 409, "ACCOMMODATION_UNAVAILABLE"),
    ],
)
def test_missing_and_unavailable_offers(
    hotel_client, hotel_service, offer_id, status_code, error_code
):
    before = deepcopy(hotel_service.repository.inventory)
    response = hotel_client.post(
        "/hotel-reservations", json=dict(VALID_BODY, offerId=offer_id)
    )

    assert response.status_code == status_code
    assert response.json()["error"]["code"] == error_code
    assert hotel_service.repository.inventory == before
    assert hotel_service.repository.reservations == {}


@pytest.mark.parametrize("path", ["/hotel-offers", "/hotel-offers/O002"])
@pytest.mark.parametrize(
    "check_in",
    ["2026-02-30", "1796860800", "2026-12-10T00:00:00", "2026-W50-4"],
)
def test_search_and_details_require_calendar_date_strings(
    hotel_client, path, check_in
):
    response = hotel_client.get(
        path, params=dict(SEARCH_PARAMS, checkIn=check_in)
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_SEARCH_REQUEST"
