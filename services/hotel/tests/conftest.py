import pytest
from fastapi.testclient import TestClient

from app.bootstrap import create_demo_service
from app.main import app


@pytest.fixture
def hotel_service():
    # 每个测试都拿到全新的库存，测试之间不会互相“抢房”。
    return create_demo_service()


@pytest.fixture
def hotel_client(monkeypatch, hotel_service):
    # 只替换测试期间的业务服务；结束后 pytest 自动恢复。
    monkeypatch.setattr("app.main.hotel_service", hotel_service)
    with TestClient(app) as client:
        yield client
