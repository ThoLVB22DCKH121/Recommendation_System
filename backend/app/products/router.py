"""HTTP endpoints for browsing the product catalog."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
import psycopg

from backend.app.core.db import get_connection
from backend.app.products import repository
from backend.app.products.schemas import ProductDetail, ProductPage, ReviewPage
from backend.app.products.catalog_groups import CatalogGroup

router = APIRouter(prefix="/api/products")


@router.get("", response_model=ProductPage)
def list_products(
    connection: Annotated[psycopg.Connection, Depends(get_connection)],
    page: Annotated[int, Query(ge=1, le=1000000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 24,
    q: Annotated[str | None, Query(max_length=200)] = None,
    category: Annotated[str | None, Query(max_length=200)] = None,
    group: CatalogGroup | None = None,
):
    """Lấy danh sách sản phẩm có bộ lọc và phân trang.
    """
    rows, total = repository.list_products(
        connection, page=page, page_size=page_size, q=q, category=category, group=group
    )
    return {"items": rows, "page": page,
            "page_size": page_size, "total": total,
            "total_pages": (total + page_size - 1) // page_size}


@router.get("/{parent_asin}", response_model=ProductDetail)
def get_product(
    parent_asin: Annotated[str, Path(min_length=1, max_length=100)],
    connection: Annotated[psycopg.Connection, Depends(get_connection)],
):
    """Tra cứu chi tiết sản phẩm theo mã Amazon.
    """
    row = repository.get_product(connection, parent_asin)
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return row


@router.get("/{parent_asin}/reviews", response_model=ReviewPage)
def list_product_reviews(
    parent_asin: Annotated[str, Path(min_length=1, max_length=100)],
    connection: Annotated[psycopg.Connection, Depends(get_connection)],
    page: Annotated[int, Query(ge=1, le=1000000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 5,
    rating: Annotated[int | None, Query(ge=1, le=5)] = None,
):
    """Đọc review theo parent_asin cho trang chi tiết.

    Đầu vào: mã sản phẩm, connection, page/page_size và số sao tùy chọn.
    Đầu ra: ReviewPage; danh sách rỗng khi chưa có review khớp bộ lọc.
    """
    rows, total = repository.list_reviews(connection, parent_asin, page=page, page_size=page_size, rating=rating)
    return {"items": rows, "page": page, "page_size": page_size,
            "total": total, "total_pages": (total + page_size - 1) // page_size}
