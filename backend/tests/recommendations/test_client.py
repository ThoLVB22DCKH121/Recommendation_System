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
            assert request.url.params['model'] in ('lightgcn', 'sasrectext', 'gru4rec')
            return httpx.Response(200, json={'parent_asins': ['D', 'B']})
        if request.url.path == '/v1/history':
            assert dict(request.url.params) == {'user_id': 'known'}
            return httpx.Response(200, json={'parent_asins': ['C', 'A']})
        assert request.url.path == '/v1/users'
        assert request.url.params['offset'] == '50'
        return httpx.Response(200, json={'users': ['other'], 'total': 51, 'next_offset': None})
    with httpx.Client(base_url='http://recommendation', transport=httpx.MockTransport(handle)) as http:
        monkeypatch.setattr(client, 'get_client', lambda: http)
        assert client.get_ranked_products('known') == ['D', 'B']
        assert client.get_ranked_products('known', 'sasrectext') == ['D', 'B']
        assert client.get_ranked_products('known', 'gru4rec') == ['D', 'B']
        assert client.get_user_history('known') == ['C', 'A']
        assert client.get_demo_users(50) == {'users': ['other'], 'total': 51, 'next_offset': None}


@pytest.mark.parametrize('failure', ['timeout', 'offline', '503', 'invalid_json', 'invalid_schema'])
@pytest.mark.parametrize('loader', [client.get_ranked_products, client.get_user_history])
def test_service_failures_are_unavailable(monkeypatch, failure, loader):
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
            loader('known')
