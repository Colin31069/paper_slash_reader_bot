CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    telegram_user_id INTEGER NOT NULL UNIQUE,
    username TEXT,
    first_name TEXT,
    is_allowed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY,
    source_type TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    normalized_filename TEXT NOT NULL,
    file_path TEXT NOT NULL,
    file_hash TEXT NOT NULL UNIQUE,
    file_size INTEGER NOT NULL,
    telegram_file_id TEXT,
    telegram_file_unique_id TEXT,
    imported_at TEXT,
    last_seen_at TEXT NOT NULL,
    import_status TEXT NOT NULL,
    parse_status TEXT NOT NULL,
    linked_paper_id INTEGER,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS papers (
    id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL UNIQUE,
    title TEXT NOT NULL,
    short_title TEXT NOT NULL,
    authors_text TEXT,
    total_pages INTEGER NOT NULL DEFAULT 0,
    total_chunks INTEGER NOT NULL DEFAULT 0,
    parse_status TEXT NOT NULL,
    parse_warnings_json TEXT,
    created_at TEXT NOT NULL,
    parsed_at TEXT,
    FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_papers_parse_status ON papers(parse_status);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY,
    paper_id INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    chunk_type TEXT NOT NULL,
    section_title TEXT,
    subsection_title TEXT,
    page_start INTEGER NOT NULL,
    page_end INTEGER NOT NULL,
    original_text TEXT NOT NULL,
    previous_chunk_id INTEGER,
    next_chunk_id INTEGER,
    word_count INTEGER NOT NULL,
    char_count INTEGER NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
    FOREIGN KEY (previous_chunk_id) REFERENCES chunks(id) ON DELETE SET NULL,
    FOREIGN KEY (next_chunk_id) REFERENCES chunks(id) ON DELETE SET NULL,
    UNIQUE (paper_id, chunk_index)
);

CREATE TABLE IF NOT EXISTS figures (
    id INTEGER PRIMARY KEY,
    paper_id INTEGER NOT NULL,
    asset_type TEXT NOT NULL,
    figure_label TEXT,
    page_number INTEGER NOT NULL,
    image_path TEXT,
    caption_text TEXT,
    inserted_after_chunk_id INTEGER,
    extraction_method TEXT NOT NULL,
    confidence_score REAL NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
    FOREIGN KEY (inserted_after_chunk_id) REFERENCES chunks(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS chunk_figures (
    id INTEGER PRIMARY KEY,
    chunk_id INTEGER NOT NULL,
    figure_id INTEGER,
    figure_label TEXT,
    relation_type TEXT NOT NULL,
    confidence_score REAL NOT NULL,
    insertion_order INTEGER NOT NULL,
    FOREIGN KEY (chunk_id) REFERENCES chunks(id) ON DELETE CASCADE,
    FOREIGN KEY (figure_id) REFERENCES figures(id) ON DELETE CASCADE,
    UNIQUE (chunk_id, insertion_order)
);

CREATE TABLE IF NOT EXISTS reading_sessions (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    paper_id INTEGER NOT NULL,
    current_chunk_id INTEGER,
    status TEXT NOT NULL,
    started_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    stopped_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
    FOREIGN KEY (current_chunk_id) REFERENCES chunks(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_reading_sessions_user_status ON reading_sessions(user_id, status);

CREATE TABLE IF NOT EXISTS user_progress (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    paper_id INTEGER NOT NULL,
    current_chunk_id INTEGER NOT NULL,
    reading_status TEXT NOT NULL,
    progress_version INTEGER NOT NULL DEFAULT 1,
    settings_snapshot_json TEXT,
    started_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    completed_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
    FOREIGN KEY (current_chunk_id) REFERENCES chunks(id) ON DELETE RESTRICT,
    UNIQUE (user_id, paper_id)
);

CREATE TABLE IF NOT EXISTS chunk_reads (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    paper_id INTEGER NOT NULL,
    chunk_id INTEGER NOT NULL,
    read_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
    FOREIGN KEY (chunk_id) REFERENCES chunks(id) ON DELETE CASCADE,
    UNIQUE (user_id, chunk_id)
);

CREATE TABLE IF NOT EXISTS bookmarks (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    paper_id INTEGER NOT NULL,
    chunk_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
    FOREIGN KEY (chunk_id) REFERENCES chunks(id) ON DELETE CASCADE,
    UNIQUE (user_id, chunk_id)
);

CREATE TABLE IF NOT EXISTS settings (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE,
    chunking_mode TEXT NOT NULL,
    paragraphs_per_chunk INTEGER,
    target_words INTEGER,
    image_delivery TEXT NOT NULL,
    timezone TEXT NOT NULL DEFAULT 'UTC',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS callback_tokens (
    id INTEGER PRIMARY KEY,
    token TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL,
    payload_json TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    consumed_at TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_callback_tokens_user_token ON callback_tokens(user_id, token);
