"""Kiểm tra API danh sách hồ sơ demo, không cần PostgreSQL."""

import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.recommendations.client import ModelUnavailable


class AuthApiTests(unittest.TestCase):
    def setUp(self):
        """Đầu vào: không có. Đầu ra: client kiểm thử, tự đóng sau mỗi test."""
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_demo_users_pagination_and_validation(self):
        with patch('backend.app.auth.router.get_demo_users') as loader:
            loader.side_effect = [{'users': [f'USER{i:03}' for i in range(50)], 'total': 73, 'next_offset': 50},
                                  {'users': [f'USER{i:03}' for i in range(50, 73)], 'total': 73, 'next_offset': None}]
            response = self.client.get('/api/auth/users')
            self.assertEqual(response.headers['cache-control'], 'no-store')
            first = response.json()
            self.assertEqual(len(first['users']), 50)
            self.assertEqual(first['next_offset'], 50)
            second = self.client.get('/api/auth/users?offset=50').json()
            self.assertEqual(len(second['users']), 23)
            self.assertIsNone(second['next_offset'])
            self.assertFalse(set(first['users']) & set(second['users']))
            self.assertEqual(self.client.get('/api/auth/users?offset=-1').status_code, 422)

    def test_users_unavailable(self):
        """Đầu vào: dịch vụ hồ sơ lỗi. Đầu ra: HTTP 503 không lộ chi tiết nội bộ."""
        with patch(
            'backend.app.auth.router.get_demo_users', side_effect=ModelUnavailable('private path')
        ), self.assertLogs('backend.app.auth.router', level='ERROR'):
            response = self.client.get('/api/auth/users')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['detail'], 'Recommendation model unavailable')
