CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS guild_members (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    realm VARCHAR(100) NOT NULL,
    class_name VARCHAR(50),
    raider_io_url VARCHAR(500),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(name, realm)
);

CREATE INDEX IF NOT EXISTS idx_guild_members_name ON guild_members(name);

CREATE TABLE IF NOT EXISTS incidents (
    id SERIAL PRIMARY KEY,
    guild_member_id INTEGER REFERENCES guild_members(id) ON DELETE CASCADE,
    guild_member_name VARCHAR(50) NOT NULL,
    detected_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    dungeon_completed_at TIMESTAMP WITH TIME ZONE,
    dungeon_name VARCHAR(100) NOT NULL,
    dungeon_level INTEGER NOT NULL,
    russian_players JSONB NOT NULL DEFAULT '[]',
    role VARCHAR(20) NOT NULL DEFAULT 'unknown',
    raider_io_run_url VARCHAR(500),
    warn_level INTEGER,
    notes TEXT,
    notified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_incidents_member ON incidents(guild_member_id);
CREATE INDEX IF NOT EXISTS idx_incidents_detected ON incidents(detected_at);
CREATE INDEX IF NOT EXISTS idx_incidents_notified ON incidents(notified);

CREATE TABLE IF NOT EXISTS checked_runs (
    id SERIAL PRIMARY KEY,
    run_url VARCHAR(500) UNIQUE NOT NULL,
    checked_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_checked_runs_url ON checked_runs(run_url);
"""

GET_WARN_COUNT_SQL = """
SELECT COUNT(*) FROM incidents
WHERE guild_member_id = %s AND warn_level IS NOT NULL
"""
