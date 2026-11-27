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
    details JSONB NOT NULL CHECK (jsonb_typeof(details) = 'object')
);
