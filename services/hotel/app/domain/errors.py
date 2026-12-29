# 定义可能发生哪些业务错误


class OfferNotFoundError(LookupError):
    """找不到用户指定的住宿选项。API 将它转换成 404。"""


class AccommodationUnavailableError(Exception):
    """至少一晚没有空房。API 将它转换成 409。"""
