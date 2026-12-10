"""Kiểm tra BFF giữ nguyên kết quả và tên mô hình SASRecText từ service HTTP."""

import httpx

from backend.app.recommendations import client, service
from backend.app.recommendations.schemas import RecommendationPage


def test_sasrectext_metadata_and_pagination(monkeypatch):
    """Đầu vào: service trả ID có thứ tự. Đầu ra: phân trang không xếp lại, strategy lấy từ service."""
    def handle(request):
        """Đầu vào: request nội bộ. Đầu ra: thứ tự và tên mô hình SASRecText."""
        return httpx.Response(200, json={'parent_asins': ['D', 'B', 'A'], 'strategy': 'sasrectext'})

    def fetch(connection, ranked, limit, offset):
        """Đầu vào: trang ID. Đầu ra: metadata nhỏ đúng thứ tự để kiểm tra không cần PostgreSQL."""
        return [dict(parent_asin=item, title=item, images=[], store=None,
                     main_category='Video Games', average_rating=0, rating_number=0, price=None)
                for item in ranked[offset:offset + limit]]

    with httpx.Client(base_url='http://recommendation', transport=httpx.MockTransport(handle)) as http:
        monkeypatch.setattr(client, 'get_client', lambda: http)
        monkeypatch.setattr(service.repository, 'fetch_ranked', fetch)
        first = RecommendationPage.model_validate(service.recommend(None, 'known', 2))
        second = RecommendationPage.model_validate(service.recommend(None, 'known', 2, offset=2))
        assert first.strategy == second.strategy == 'sasrectext'
        assert [item.parent_asin for item in first.items] == ['D', 'B']
        assert [item.parent_asin for item in second.items] == ['A']
        assert first.has_more and not second.has_more
