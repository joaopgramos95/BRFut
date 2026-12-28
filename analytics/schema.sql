CREATE TABLE IF NOT EXISTS sessions (
 sid TEXT PRIMARY KEY, player TEXT NOT NULL, platform TEXT NOT NULL, country TEXT NOT NULL,
 started INTEGER NOT NULL, seconds INTEGER NOT NULL, clubs TEXT NOT NULL,
 live INTEGER NOT NULL, quick INTEGER NOT NULL, seasons INTEGER NOT NULL, revision INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS by_start ON sessions(started);
CREATE INDEX IF NOT EXISTS by_player ON sessions(player,started);
