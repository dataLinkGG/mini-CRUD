CREATE TABLE nutrition_catalog (
    category TEXT PRIMARY KEY,
    protein_g DOUBLE PRECISION NOT NULL CHECK (protein_g >= 0),
    carbs_g DOUBLE PRECISION NOT NULL CHECK (carbs_g >= 0),
    fat_g DOUBLE PRECISION NOT NULL CHECK (fat_g >= 0)
);

INSERT INTO nutrition_catalog (category, protein_g, carbs_g, fat_g) VALUES
    ('produce', 2, 8, 0),
    ('dairy', 8, 6, 8),
    ('meat', 25, 0, 12),
    ('grain', 4, 30, 1),
    ('pantry', 3, 15, 8);

CREATE TABLE diet_targets (
    user_id INTEGER PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    protein_g DOUBLE PRECISION NOT NULL CHECK (protein_g > 0 AND protein_g <= 300),
    carbs_g DOUBLE PRECISION NOT NULL CHECK (carbs_g > 0 AND carbs_g <= 800),
    fat_g DOUBLE PRECISION NOT NULL CHECK (fat_g > 0 AND fat_g <= 300),
    max_portions_per_day INTEGER NOT NULL CHECK (max_portions_per_day BETWEEN 1 AND 6)
);

CREATE TABLE fridge_items (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    category TEXT NOT NULL REFERENCES nutrition_catalog (category),
    portions DOUBLE PRECISION NOT NULL CHECK (portions > 0),
    purchased_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    CHECK (expires_at > purchased_at)
);

CREATE INDEX idx_fridge_items_user_purchased ON fridge_items (user_id, purchased_at);

CREATE TABLE consumption_log (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    category TEXT NOT NULL,
    portions DOUBLE PRECISION NOT NULL CHECK (portions > 0),
    consumed_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_consumption_user_time ON consumption_log (user_id, consumed_at);

CREATE TABLE ingredient_setpoints (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    category TEXT NOT NULL,
    portions DOUBLE PRECISION NOT NULL CHECK (portions > 0),
    status TEXT NOT NULL CHECK (status IN ('proposed', 'accepted', 'rejected')),
    UNIQUE (user_id, name)
);

GRANT SELECT ON nutrition_catalog TO app_rw;
GRANT SELECT, INSERT, UPDATE, DELETE ON diet_targets, fridge_items, consumption_log, ingredient_setpoints TO app_rw;
GRANT USAGE, SELECT ON SEQUENCE
    fridge_items_id_seq,
    consumption_log_id_seq,
    ingredient_setpoints_id_seq
TO app_rw;
