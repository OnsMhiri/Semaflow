-- =============================================================================
-- Semaflow · users table  (essentials only — matches the sign-up form)
-- Runs once on first postgres container startup (docker-entrypoint-initdb.d)
-- =============================================================================

CREATE TABLE IF NOT EXISTS users (
    id            SERIAL       PRIMARY KEY,
    full_name     VARCHAR(255) NOT NULL,
    email         VARCHAR(255) UNIQUE NOT NULL,
    username      VARCHAR(64)  UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- Default admin  (password: admin123)
INSERT INTO users (full_name, email, username, password_hash)
VALUES (
    'Platform Administrator',
    'admin@semaflow.local',
    'admin',
    '$2b$12$CPzrvmkYSQ5UUiohKVHkGe7TCdSA4J0Rbv1LxRSie.w7vhqcgU69.'
)
ON CONFLICT (username) DO NOTHING;
