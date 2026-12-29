# 1. 导入：Python 工具、FastAPI 工具、项目代码
from datetime import date
from typing import Annotated

from fastapi import FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.bootstrap import create_demo_service
from app.domain.errors import AccommodationUnavailableError, OfferNotFoundError
from app.domain.hotel_offer import HotelOffer
from app.schemas import (
    ErrorResponse,
    HotelOfferDetailsResponse,
    HotelSearchResponse,
    ReservationRequest,
    ReservationResponse,
    StayDate,
)


# 2. 初始化：创建应用，并准备好带有示例数据的业务服务
app = FastAPI()
hotel_service = create_demo_service()


# 3. 响应转换：搜索和详情共用相同的字段，错误共用相同的结构
def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def offer_response(offer: HotelOffer, check_in: date, check_out: date) -> dict:
    return {
        "offerId": offer.offer_id,
        "hotelId": offer.hotel.hotel_id,
        "hotelName": offer.hotel.name,
        "destination": offer.hotel.destination,
        "roomTypeId": offer.room_type_id,
        "checkIn": check_in,
        "checkOut": check_out,
    }


# 4. 参数校验错误：缺少参数或格式错误时，由 FastAPI 调用这个函数
@app.exception_handler(RequestValidationError)
def handle_request_validation_error(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    # POST 的 JSON 请求体错误，使用预订错误码。
    if request.method == "POST" and request.url.path == "/hotel-reservations":
        return error_response(
            400,
            "INVALID_RESERVATION_REQUEST",
            "Missing or invalid reservation fields",
        )
    return error_response(
        400,
        "INVALID_SEARCH_REQUEST",
        "Missing or invalid search parameters",
    )


# 5. 健康检查：确认应用能响应 HTTP 请求
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# 6. 搜索接口：根据城市和日期，返回可入住的住宿选项列表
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
    check_in: Annotated[StayDate, Query(alias="checkIn")],
    check_out: Annotated[StayDate, Query(alias="checkOut")],
):
    # 把查询条件交给 Service，由它检查业务规则和每晚库存
    try:
        offers = hotel_service.search_offers(destination, check_in, check_out)
    except ValueError as error:
        # 将业务参数错误转换成 HTTP 400 响应
        return error_response(400, "INVALID_SEARCH_REQUEST", str(error))

    # 将 HotelOffer 对象整理成符合响应模型的字典
    results = []

    for offer in offers:
        results.append(offer_response(offer, check_in, check_out))

    return {"offers": results}


# 7. 详情接口：根据选项编号和日期，返回该选项及其可入住状态
@app.get(
    "/hotel-offers/{offerId}",
    response_model=HotelOfferDetailsResponse,
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Missing or invalid search parameters",
        },
        404: {
            "model": ErrorResponse,
            "description": "Offer not found",
        },
    },
)
def get_hotel_offer(
    offer_id: Annotated[str, Path(alias="offerId")],
    check_in: Annotated[StayDate, Query(alias="checkIn")],
    check_out: Annotated[StayDate, Query(alias="checkOut")],
):
    # Service 返回两个值：住宿选项对象、是否可入住
    try:
        offer, available = hotel_service.get_offer_details(
            offer_id,
            check_in,
            check_out,
        )
    except ValueError as error:
        # 参数不符合业务规则：返回 HTTP 400
        return error_response(400, "INVALID_SEARCH_REQUEST", str(error))
    except OfferNotFoundError as error:
        # 找不到这个住宿选项：返回 HTTP 404
        return error_response(404, "OFFER_NOT_FOUND", str(error))

    # 选项存在就返回详情；没空房时 available 为 False，仍是正常查询结果
    result = offer_response(offer, check_in, check_out)
    result["availableForStay"] = available
    return result


# 8. 预订接口：接收 JSON 请求体，成功后返回 201 和预订信息
@app.post(
    "/hotel-reservations",
    status_code=201,
    response_model=ReservationResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid reservation fields"},
        404: {"model": ErrorResponse, "description": "Offer not found"},
        409: {"model": ErrorResponse, "description": "Accommodation unavailable"},
    },
)
def create_hotel_reservation(body: ReservationRequest):
    try:
        reservation = hotel_service.create_reservation(
            body.traveller_id,
            body.offer_id,
            body.check_in,
            body.check_out,
        )
    except ValueError as error:
        return error_response(400, "INVALID_RESERVATION_REQUEST", str(error))
    except OfferNotFoundError as error:
        return error_response(404, "OFFER_NOT_FOUND", str(error))
    except AccommodationUnavailableError as error:
        return error_response(409, "ACCOMMODATION_UNAVAILABLE", str(error))

    return {
        "reservationId": reservation.reservation_id,
        "travellerId": reservation.traveller_id,
        "offerId": reservation.offer_id,
        "checkIn": reservation.check_in,
        "checkOut": reservation.check_out,
        "status": reservation.status,
    }
