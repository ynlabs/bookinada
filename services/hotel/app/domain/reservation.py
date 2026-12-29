from datetime import date


class Reservation:
    """一次成功的预订：一位旅客、一个住宿选项、一段入住日期。"""

    def __init__(
        self,
        reservation_id: str,
        traveller_id: str,
        offer_id: str,
        check_in: date,
        check_out: date,
    ) -> None:
        self.reservation_id = reservation_id
        self.traveller_id = traveller_id
        self.offer_id = offer_id
        self.check_in = check_in
        self.check_out = check_out
        self.status = "confirmed"
