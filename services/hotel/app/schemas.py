from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field


def parse_stay_date(value: object) -> date:
    """HTTP 日期使用 YYYY-MM-DD，不把数字时间戳或日期时间当作入住日期。"""
    if type(value) is date:
        return value
    if not isinstance(value, str) or len(value) != 10:
        raise ValueError("date must use YYYY-MM-DD")
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("date must use YYYY-MM-DD")
    return parsed


# 仍然是 date，只是在 FastAPI/Pydantic 转换前先检查输入格式。
StayDate = Annotated[date, BeforeValidator(parse_stay_date)]


class HotelOfferResponse(BaseModel):
    offer_id: str = Field(alias="offerId")
    hotel_id: str = Field(alias="hotelId")
    hotel_name: str = Field(alias="hotelName")
    destination: str
    room_type_id: str = Field(alias="roomTypeId")
    check_in: date = Field(alias="checkIn")
    check_out: date = Field(alias="checkOut")


class HotelOfferDetailsResponse(HotelOfferResponse):
    available_for_stay: bool = Field(alias="availableForStay")


class HotelSearchResponse(BaseModel):
    offers: list[HotelOfferResponse]


class ReservationRequest(BaseModel):
    # 契约只允许下面四个字段，例如 rooms、price 都不是当前接口的输入。
    model_config = ConfigDict(extra="forbid")

    traveller_id: str = Field(alias="travellerId", min_length=1, pattern=r"\S")
    offer_id: str = Field(alias="offerId", min_length=1, pattern=r"\S")
    check_in: StayDate = Field(alias="checkIn")
    check_out: StayDate = Field(alias="checkOut")


class ReservationResponse(BaseModel):
    reservation_id: str = Field(alias="reservationId")
    traveller_id: str = Field(alias="travellerId")
    offer_id: str = Field(alias="offerId")
    check_in: date = Field(alias="checkIn")
    check_out: date = Field(alias="checkOut")
    status: Literal["confirmed"]


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
