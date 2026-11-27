"""Stream Amazon JSONL/JSONL.GZ metadata into PostgreSQL in one transaction."""

import argparse
from collections import Counter
from decimal import Decimal, InvalidOperation
import gzip
import json
import math
from pathlib import Path

from psycopg.types.json import Jsonb


def normalize_product(raw, stats):
    """Keep catalog fields; unknown prices remain NULL rather than an invented zero."""
    if not isinstance(raw, dict):
        raise ValueError('Product must be an object')
    asin = raw.get('parent_asin')
    if not isinstance(asin, str) or not asin.strip() or '\0' in asin:
        raise ValueError('Invalid parent_asin')
    title = raw.get('title') or ''
    if not isinstance(title, str):
        raise ValueError('Invalid title')
    rating, count = raw.get('average_rating'), raw.get('rating_number')
    if (isinstance(rating, bool) or not isinstance(rating, (int, float))
            or not math.isfinite(rating) or not 0 <= rating <= 5):
        raise ValueError('Invalid average_rating')
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError('Invalid rating_number')
    price = raw.get('price')
    if price is None:
        stats['missing_price'] += 1
    else:
        try:
            if isinstance(price, bool):
                raise InvalidOperation
            price = Decimal(str(price))
            if not price.is_finite() or price < 0:
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            price = None
            stats['unusable_price'] += 1
    result = {'parent_asin': asin.strip(), 'title': title, 'average_rating': rating,
              'rating_number': count, 'price': price}
    for field in ('store', 'main_category'):
        value = raw.get(field)
        if value is not None and not isinstance(value, str):
            raise ValueError(f'Invalid {field}')
        result[field] = value
    for field in ('categories', 'features', 'description'):
        value = raw.get(field) or []
        if not isinstance(value, list) or any(not isinstance(part, str) for part in value):
            raise ValueError(f'Invalid {field}')
        result[field] = value
    result['images'] = raw.get('images') or []
    result['details'] = raw.get('details') if raw.get('details') is not None else {}
    if (not isinstance(result['images'], list)
            or any(not isinstance(image, dict) for image in result['images'])
            or not isinstance(result['details'], dict)):
        raise ValueError('Invalid images or details')
    return result


def read_products(path, stats, *, allowed_asins=None, skip_invalid=False):
    """Yield normalized records with line-numbered errors; optional catalog filter."""
    path = Path(path)
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rt', encoding='utf-8') as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
                if allowed_asins is not None and isinstance(raw, dict) and raw.get('parent_asin') not in allowed_asins:
                    stats['outside_model_catalog'] += 1
                    continue
                yield normalize_product(raw, stats)
            except (ValueError, TypeError) as exc:
                if skip_invalid:
                    stats['invalid_records'] += 1
                    continue
                raise ValueError(f'Line {line_number}: {exc}') from exc


FIELDS = ('parent_asin', 'title', 'store', 'main_category', 'average_rating',
          'rating_number', 'price', 'categories', 'features', 'description', 'images', 'details')
JSON_FIELDS = {'categories', 'features', 'description', 'images', 'details'}
UPSERT = ('INSERT INTO products (' + ','.join(FIELDS) + ') VALUES ('
          + ','.join(['%s'] * len(FIELDS)) + ') ON CONFLICT (parent_asin) DO UPDATE SET '
          + ','.join(f'{field}=EXCLUDED.{field}' for field in FIELDS if field != 'parent_asin'))


def import_products(path, connection, *, allowed_asins=None, skip_invalid=False):
    """Upsert a stream atomically; a bad later line rolls back earlier full batches."""
    stats = Counter()
    with connection.transaction():
        with connection.cursor() as cursor:
            batch = []
            for product in read_products(path, stats, allowed_asins=allowed_asins, skip_invalid=skip_invalid):
                batch.append(tuple(Jsonb(product[field]) if field in JSON_FIELDS else product[field]
                                   for field in FIELDS))
                stats['records'] += 1
                if len(batch) == 1000:
                    cursor.executemany(UPSERT, batch)
                    batch.clear()
            if batch:
                cursor.executemany(UPSERT, batch)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--skip-invalid', action='store_true')
    parser.add_argument('--mapping', type=Path, help='Optional JSON object keyed by allowed parent_asin')
    args = parser.parse_args()
    allowed = set(json.loads(args.mapping.read_text())) if args.mapping else None
    if args.dry_run:
        stats = Counter()
        stats['records'] = sum(1 for _ in read_products(args.path, stats, allowed_asins=allowed,
                                                       skip_invalid=args.skip_invalid))
    else:
        import psycopg
        from backend.app.config import database_settings
        dsn, options = database_settings()
        with psycopg.connect(dsn, **options) as connection:
            connection.execute((Path(__file__).parent/'schema.sql').read_text())
            stats = import_products(args.path, connection, allowed_asins=allowed,
                                    skip_invalid=args.skip_invalid)
    print(json.dumps(dict(stats), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
