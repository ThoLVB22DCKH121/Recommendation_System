"""Kiểm tra API lịch sử, phân trang và lỗi giữa BFF với service mô hình."""

from decimal import Decimal
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.db import get_connection
from backend.app.recommendations import router, service
from backend.app.recommendations.client import ModelUnavailable


@pytest.fixture
def history_client(monkeypatch):
    """Đầu vào: không có DB; đầu ra: client với demo bật và dependency kết nối được thay thế."""
    app.dependency_overrides[get_connection] = lambda: None
    monkeypatch.setattr(router, 'recommendation_demo_enabled', lambda: True)
    with TestClient(app) as client:
        yield client


def test_history_pagination_and_product_contract(history_client, monkeypatch):
    """Đầu vào: trang hai của ba ID; đầu ra: metadata/giá USD, tổng và offset đúng, không gọi rank."""
    loader = Mock(return_value=['C', 'A', 'B'])
    fetch = Mock(return_value=[dict(parent_asin='B', title='Game B', store=None, main_category='Video Games',
                                   average_rating=4.5, rating_number=12, price=Decimal('12.99'), images=[])])
    rank = Mock(side_effect=AssertionError('History must not rank'))
    monkeypatch.setattr(service, 'get_user_history', loader)
    monkeypatch.setattr(service, 'get_ranked_products', rank)
    monkeypatch.setattr(service.repository, 'fetch_products_in_order', fetch)
    response = history_client.get('/api/recommendations/history?user_id=known&limit=2&page=2')
    assert response.status_code == 200
    data = response.json()
    assert data['page'] == 2 and data['page_size'] == 2
    assert data['total'] == 3 and data['total_pages'] == 2
    assert data['items'][0]['parent_asin'] == 'B'
    assert data['items'][0]['price'] == '12.99'
    assert response.headers['cache-control'] == 'no-store'
    loader.assert_called_once_with('known')
    fetch.assert_called_once_with(None, ['C', 'A', 'B'], 2, 2)
    rank.assert_not_called()


def test_history_empty_out_of_range_and_unknown_profile(history_client, monkeypatch):
    """Đầu vào: lịch sử rỗng, trang quá cuối hoặc user lạ; đầu ra: 200 rỗng hoặc 404 tương ứng."""
    loader = Mock(return_value=[])
    fetch = Mock(return_value=[])
    monkeypatch.setattr(service, 'get_user_history', loader)
    monkeypatch.setattr(service.repository, 'fetch_products_in_order', fetch)
    assert history_client.get('/api/recommendations/history?user_id=known').json() == {
        'items': [], 'page': 1, 'page_size': 10, 'total': 0, 'total_pages': 0,
    }
    loader.return_value = ['C', 'A']
    data = history_client.get('/api/recommendations/history?user_id=known&page=2').json()
    assert data['items'] == [] and data['total'] == 2 and data['total_pages'] == 1
    fetch.assert_called_with(None, ['C', 'A'], 10, 10)
    fetch.reset_mock()
    loader.return_value = None
    assert history_client.get('/api/recommendations/history?user_id=missing').status_code == 404
    fetch.assert_not_called()


def test_history_validation_disabled_demo_and_service_failure(history_client, monkeypatch):
    """Đầu vào: request lỗi hoặc service lỗi; đầu ra: không gọi thừa service và trả mã lỗi chung."""
    loader = Mock(side_effect=ModelUnavailable('private artifact path'))
    monkeypatch.setattr(service, 'get_user_history', loader)
    for query in ('', 'user_id=', 'user_id=a%20b', 'user_id=known&limit=0', 'user_id=known&limit=51',
                  'user_id=known&page=0', 'user_id=known&page=1000001'):
        assert history_client.get('/api/recommendations/history?' + query).status_code == 422
    monkeypatch.setattr(router, 'recommendation_demo_enabled', lambda: False)
    assert history_client.get('/api/recommendations/history?user_id=known').status_code == 403
    loader.assert_not_called()
    monkeypatch.setattr(router, 'recommendation_demo_enabled', lambda: True)
    response = history_client.get('/api/recommendations/history?user_id=known')
    assert response.status_code == 503
    assert response.json() == {'detail': 'Recommendation model unavailable'}
