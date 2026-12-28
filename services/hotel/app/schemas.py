from datetime import date

from pydantic import BaseModel, Field


class HotelOfferResponse(BaseModel):
    offer_id: str = Field(alias="offerId")
    hotel_id: str = Field(alias="hotelId")
    hotel_name: str = Field(alias="hotelName")
    destination: str
    room_type_id: str = Field(alias="roomTypeId")
    check_in: date = Field(alias="checkIn")
    check_out: date = Field(alias="checkOut")


class HotelSearchResponse(BaseModel):
    offers: list[HotelOfferResponse]


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
