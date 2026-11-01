UPDATE users SET email = lower(email);

ALTER TABLE users DROP CONSTRAINT users_email_key;
CREATE UNIQUE INDEX users_email_lower_idx ON users (lower(email));

ALTER TABLE users ALTER COLUMN password_hash TYPE TEXT;
