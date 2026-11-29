"""HTTP endpoints for browsing the product catalog."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
import psycopg

from backend.app.core.db import get_connection
from backend.app.products import repository
from backend.app.products.schemas import ProductDetail, ProductPage, present_product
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

    Đầu vào: connection: PostgreSQL; page/page_size đã kiểm tra; q tìm tên, category khớp chính xác, group tùy chọn.
    Đầu ra: Dict ProductPage gồm items, page, page_size, total, total_pages.
    """
    rows, total = repository.list_products(
        connection, page=page, page_size=page_size, q=q, category=category, group=group
    )
    return {"items": [present_product(row) for row in rows], "page": page,
            "page_size": page_size, "total": total,
            "total_pages": (total + page_size - 1) // page_size}


@router.get("/categories", response_model=list[str])
def list_categories(connection: Annotated[psycopg.Connection, Depends(get_connection)]):
    """Lấy danh mục thực tế cho bộ lọc giao diện.

    Đầu vào: connection: kết nối PostgreSQL dict-row.
    Đầu ra: list[str] main_category không rỗng, không trùng, sắp tăng dần.
    """
    return repository.list_categories(connection)


@router.get("/{parent_asin}", response_model=ProductDetail)
def get_product(
    parent_asin: Annotated[str, Path(min_length=1, max_length=100)],
    connection: Annotated[psycopg.Connection, Depends(get_connection)],
):
    """Tra cứu chi tiết sản phẩm theo mã Amazon.

    Đầu vào: connection: PostgreSQL; parent_asin: mã sản phẩm.
    Đầu ra: Dict ProductDetail; HTTP 404 nếu không tồn tại.
    """
    row = repository.get_product(connection, parent_asin)
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return present_product(row)
