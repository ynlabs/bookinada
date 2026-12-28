from datetime import date
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.bootstrap import create_demo_service
from app.schemas import ErrorResponse, HotelSearchResponse

app = FastAPI()
hotel_service = create_demo_service()


@app.exception_handler(RequestValidationError)
def handle_request_validation_error(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "code": "INVALID_SEARCH_REQUEST",
                "message": "Missing or invalid search parameters",
            }
        },
    )


@app.get(
    "/hotel-offers",
    response_model=HotelSearchResponse,
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Missing or invalid search parameters",
        }
    },
)
def search_hotel_offers(
    destination: str,
    check_in: date = Query(alias="checkIn"),
    check_out: date = Query(alias="checkOut"),
):
    try:
        offers = hotel_service.search_offers(destination, check_in, check_out)
    except ValueError as error:
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": "INVALID_SEARCH_REQUEST",
                    "message": str(error),
                }
            },
        )

    results = []

    for offer in offers:
        results.append(
            {
                "offerId": offer.offer_id,
                "hotelId": offer.hotel.hotel_id,
                "hotelName": offer.hotel.name,
                "destination": offer.hotel.destination,
                "roomTypeId": offer.room_type_id,
                "checkIn": check_in,
                "checkOut": check_out,
            }
        )

    return {"offers": results}
