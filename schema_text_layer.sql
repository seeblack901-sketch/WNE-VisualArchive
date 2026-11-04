CREATE TABLE IF NOT EXISTS articles(id TEXT PRIMARY KEY,event_id TEXT,source_url TEXT,title TEXT,text TEXT,text_hash TEXT UNIQUE,wayback_url TEXT,recovered INTEGER DEFAULT 0,extracted_at TEXT,rights_status TEXT DEFAULT "unknown",authenticity_lane TEXT DEFAULT "unverified");
CREATE TABLE IF NOT EXISTS quotes(id TEXT PRIMARY KEY,article_id TEXT,event_id TEXT,speaker TEXT,text TEXT);
CREATE TABLE IF NOT EXISTS claims(id TEXT PRIMARY KEY,event_id TEXT,statement TEXT,status TEXT DEFAULT "unassessed",confidence REAL DEFAULT 0.0);
CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts USING fts5(title,text);
CREATE VIRTUAL TABLE IF NOT EXISTS quotes_fts USING fts5(text,speaker);
CREATE VIRTUAL TABLE IF NOT EXISTS claims_fts USING fts5(statement);
