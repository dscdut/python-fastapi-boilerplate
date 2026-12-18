INSERT INTO roles (name) VALUES ('admin'), ('member') ON CONFLICT (name) DO NOTHING;

ALTER TABLE users
    ADD COLUMN role VARCHAR(50) NOT NULL DEFAULT 'member' REFERENCES roles(name),
    ADD COLUMN password_hash TEXT;
