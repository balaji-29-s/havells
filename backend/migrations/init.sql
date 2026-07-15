-- ─────────────────────────────────────────────────────────────────
-- Havells Insight OS — PostgreSQL Schema Initialization
-- Run once at database creation. SQLAlchemy handles subsequent migrations.
-- ─────────────────────────────────────────────────────────────────

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";  -- For trigram-based text search

-- Performance indexes will be created by SQLAlchemy models.
-- This script handles initial database setup only.

-- Create application user with limited privileges (production)
-- DO $$
-- BEGIN
--   IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'havells_app') THEN
--     CREATE ROLE havells_app WITH LOGIN PASSWORD 'change_me';
--   END IF;
-- END
-- $$;

-- GRANT CONNECT ON DATABASE havells_insight TO havells_app;
-- GRANT USAGE ON SCHEMA public TO havells_app;
-- GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO havells_app;
-- GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO havells_app;
