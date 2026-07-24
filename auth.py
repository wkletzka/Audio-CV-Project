# ---------- Password authorization ----------
import bcrypt # using bcrypt to securely hash/convert and verify passwords

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode()) # byte to byte comparison



# For reference - postgreSQL table contents:
# CREATE TABLE users (
#     id SERIAL PRIMARY KEY,
#     username TEXT UNIQUE NOT NULL,
#     password_hash TEXT NOT NULL,
#     created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
# );

# CREATE TABLE sessions (
#     id SERIAL PRIMARY KEY,
#     user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
#     start_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
#     end_time TIMESTAMP,
#     duration_seconds INTEGER
# );

# CREATE TABLE recordings (
#     id SERIAL PRIMARY KEY,
#     user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
#     created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
#     duration_seconds REAL,
#     audio BYTEA
# );

# CREATE TABLE user_stats (
#     user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
#     total_notes_played INTEGER DEFAULT 0,
#     total_time_played INTEGER DEFAULT 0,
#     total_recordings INTEGER DEFAULT 0,
#     favorite_note TEXT,
#     highest_note TEXT,
#     lowest_note TEXT
# );