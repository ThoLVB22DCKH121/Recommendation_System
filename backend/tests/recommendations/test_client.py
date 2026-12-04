"""Kiểm tra ranh giới HTTP với service khuyến nghị; không cần model trong backend."""

import httpx
import pytest

from backend.app.recommendations import client


def test_ranking_and_profiles_over_http(monkeypatch):
    """Đầu vào: response service nội bộ. Đầu ra: giữ thứ tự ID và phân trang hồ sơ."""
    def handle(request):
        """Đầu vào: HTTP request. Đầu ra: hợp đồng API giả cho đúng endpoint/query."""
        if request.url.path == '/v1/ranking':
            assert request.url.params['user_id'] == 'known'
            return httpx.Response(200, json={'parent_asins': ['D', 'B']})
        assert request.url.path == '/v1/users'
        assert request.url.params['offset'] == '50'
        return httpx.Response(200, json={'users': ['other'], 'total': 51, 'next_offset': None})
    with httpx.Client(base_url='http://recommendation', transport=httpx.MockTransport(handle)) as http:
        monkeypatch.setattr(client, 'get_client', lambda: http)
        assert client.get_ranked_products('known') == ['D', 'B']
        assert client.get_demo_users(50) == {'users': ['other'], 'total': 51, 'next_offset': None}


@pytest.mark.parametrize('failure', ['timeout', 'offline', '503', 'invalid_json', 'invalid_schema'])
def test_service_failures_are_unavailable(monkeypatch, failure):
    """Đầu vào: lỗi kết nối, timeout hoặc response sai. Đầu ra: lỗi chung để router trả 503."""
    def handle(request):
        """Đầu vào: request. Đầu ra: lỗi dịch vụ giả lập để kiểm tra ranh giới mạng."""
        if failure == 'timeout':
            raise httpx.ReadTimeout('private address', request=request)
        if failure == 'offline':
            raise httpx.ConnectError('private address', request=request)
        if failure == '503':
            return httpx.Response(503)
        if failure == 'invalid_json':
            return httpx.Response(200, text='not json')
        return httpx.Response(200, json={'parent_asins': {}})
    with httpx.Client(base_url='http://recommendation', transport=httpx.MockTransport(handle)) as http:
        monkeypatch.setattr(client, 'get_client', lambda: http)
        with pytest.raises(client.ModelUnavailable):
            client.get_ranked_products('known')


def test_guest_does_not_call_service(monkeypatch):
    """Đầu vào: khách. Đầu ra: None; không tạo kết nối HTTP."""
    def unexpected():
        """Đầu vào: không có. Đầu ra: lỗi nếu khách vô tình gọi service."""
        raise AssertionError('Guest called recommendation service')
    monkeypatch.setattr(client, 'get_client', unexpected)
    assert client.get_ranked_products(None) is None
