import pytest
from helpers import ADMIN_KEY, report_form

from app.server import create_app
from app.settings import load_settings


@pytest.fixture
def make_client(tmp_path):
    def make(**env):
        settings = load_settings({"DATA_DIR": str(tmp_path), "ADMIN_KEY": ADMIN_KEY, **env})
        return create_app(settings).test_client()

    return make


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def post_report(client):
    def post(**fields):
        return client.post("/api/reports", data=report_form(**fields))

    return post
