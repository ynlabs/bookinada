import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.mark.parametrize(
    "check_in, check_out",
    [
        ("abc", "2026-12-12"),  # 日期无法解析
        ("2026-12-10", "2026-12-10"),  # 入住与退房同日
        ("2026-12-12", "2026-12-10"),  # 退房早于入住
    ],
)
def test_search_offers_rejects_invalid_dates(check_in, check_out):
    response = client.get(
        "/hotel-offers",
        params={
            "destination": "Munich",
            "checkIn": check_in,
            "checkOut": check_out,
        },
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_SEARCH_REQUEST"


def test_search_offers_returns_400_when_parameters_are_missing():

    response = client.get("/hotel-offers")

    assert response.status_code == 400

    body = response.json()
    assert body["error"]["code"] == "INVALID_SEARCH_REQUEST"


def test_search_offers_returns_only_available_options():
    response = client.get(
        "/hotel-offers",
        params={
            "destination": "Munich",
            "checkIn": "2026-12-10",
            "checkOut": "2026-12-12",
        },
    )

    assert response.status_code == 200

    body = response.json()
    offers = body["offers"]

    assert len(offers) == 1
    assert offers[0]["offerId"] == "O002"
    assert offers[0]["checkIn"] == "2026-12-10"
    assert offers[0]["checkOut"] == "2026-12-12"


def test_health_returns_ok():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "offer_id, room_type, expected_available",
    [
        ("O002", "deluxe", True),
        ("O001", "standard", False),
    ],
)
def test_offer_details_returns_availability(
    offer_id,
    room_type,
    expected_available,
):
    response = client.get(
        f"/hotel-offers/{offer_id}",
        params={
            "checkIn": "2026-12-10",
            "checkOut": "2026-12-12",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "offerId": offer_id,
        "hotelId": "H001",
        "hotelName": "Isar Hotel",
        "destination": "Munich",
        "roomTypeId": room_type,
        "checkIn": "2026-12-10",
        "checkOut": "2026-12-12",
        "availableForStay": expected_available,
    }


def test_offer_details_returns_404_when_not_found():
    response = client.get(
        "/hotel-offers/O999",
        params={
            "checkIn": "2026-12-10",
            "checkOut": "2026-12-12",
        },
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "OFFER_NOT_FOUND"


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"checkIn": "abc", "checkOut": "2026-12-12"},
        {"checkIn": "2026-12-10", "checkOut": "2026-12-10"},
        {"checkIn": "2026-12-12", "checkOut": "2026-12-10"},
    ],
)
def test_offer_details_rejects_invalid_parameters(params):
    response = client.get("/hotel-offers/O002", params=params)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_SEARCH_REQUEST"
