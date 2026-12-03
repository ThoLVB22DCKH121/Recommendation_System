CREATE TABLE IF NOT EXISTS products (
    parent_asin TEXT PRIMARY KEY CHECK (length(trim(parent_asin)) > 0),
    title TEXT NOT NULL,
    store TEXT,
    main_category TEXT,
    average_rating NUMERIC(3,2) NOT NULL CHECK (average_rating BETWEEN 0 AND 5),
    rating_number INTEGER NOT NULL CHECK (rating_number >= 0),
    price NUMERIC CHECK (price >= 0),
    categories JSONB NOT NULL CHECK (jsonb_typeof(categories) = 'array'),
    features JSONB NOT NULL CHECK (jsonb_typeof(features) = 'array'),
    description JSONB NOT NULL CHECK (jsonb_typeof(description) = 'array'),
    images JSONB NOT NULL CHECK (jsonb_typeof(images) = 'array'),
    details JSONB NOT NULL CHECK (jsonb_typeof(details) = 'object'),
    catalog_group TEXT GENERATED ALWAYS AS (CASE
 WHEN NOT (categories ? 'Video Games')
   OR COALESCE(main_category, '') IN ('Books', 'Movies & TV', 'Digital Music', 'Audible Audiobooks')
   OR title ~* '\m(paperback|hardcover|blu-ray|soundtrack|gift card)\M'
   OR COALESCE(details->>'Binding', '') IN ('Paperback', 'Hardcover', 'Blu-ray', 'DVD', 'Audio CD') THEN NULL
 WHEN categories ? 'Virtual Reality' THEN 'vr'
 WHEN categories ? 'Controllers' THEN 'controllers'
 WHEN categories ? 'Headsets' THEN 'headsets'
 WHEN categories ?| ARRAY['Gaming Keyboards', 'Gaming Mice'] THEN 'keyboard_mouse'
 WHEN categories ? 'Games' AND NOT (categories ? 'Accessories') THEN
   CASE WHEN categories ? 'Legacy Systems' THEN 'retro'
        WHEN categories ? 'Nintendo Switch' THEN 'switch'
        WHEN categories ?| ARRAY['PlayStation 4', 'PlayStation 5'] THEN 'playstation'
        WHEN categories ?| ARRAY['Xbox One', 'Xbox Series X & S'] THEN 'xbox'
        WHEN categories ? 'PC' THEN 'pc' END
 END) STORED
);

CREATE INDEX IF NOT EXISTS products_catalog_group_idx ON products (catalog_group, parent_asin);


CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY CHECK (length(trim(user_id)) > 0)
);

CREATE TABLE IF NOT EXISTS reviews (
    review_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_key TEXT NOT NULL UNIQUE CHECK (length(trim(source_key)) > 0),
    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    parent_asin TEXT NOT NULL REFERENCES products(parent_asin) ON DELETE RESTRICT,
    rating NUMERIC(3,2) NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title TEXT,
    text TEXT,
    reviewed_at TIMESTAMPTZ NOT NULL,
    helpful_vote INTEGER NOT NULL CHECK (helpful_vote >= 0),
    verified_purchase BOOLEAN NOT NULL
);

CREATE INDEX IF NOT EXISTS reviews_product_time_idx
    ON reviews (parent_asin, reviewed_at DESC, review_id DESC);

CREATE INDEX IF NOT EXISTS reviews_user_time_idx
    ON reviews (user_id, reviewed_at DESC, review_id DESC);
