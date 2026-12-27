--set timezone
ALTER DATABASE postgres SET timezone = 'Africa/Nairobi';


DROP TABLE IF EXISTS mothers;
CREATE TABLE mothers (
    lid VARCHAR(32) UNIQUE NOT NULL PRIMARY KEY,
    start_week INTEGER NOT NULL,
    start_date DATE NOT NULL DEFAULT CURRENT_DATE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    region VARCHAR(50),
    county VARCHAR(50),
    language VARCHAR(5) NOT NULL DEFAULT 'en',
    registration_step VARCHAR(50) NOT NULL DEFAULT 'complete'
);

CREATE INDEX idx_mothers_active
ON mothers(active);


DROP TABLE IF EXISTS tips;
CREATE TABLE tips (
    day INTEGER PRIMARY KEY,
    message TEXT NOT NULL,
    message_sw TEXT
);