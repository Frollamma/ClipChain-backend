from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timedelta
import sqlite3

app = FastAPI(title="CCT Video API")

DB_PATH = "cct.db"
TOKENS_PER_LIKE = 10
TOKENS_PER_STREAK = [50, 100, 170, 250, 350, 450, 500]


# --- Database setup ---
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        """
    CREATE TABLE IF NOT EXISTS users (
        user_id TEXT PRIMARY KEY,
        streak INTEGER DEFAULT 0,
        last_claim TEXT
    )
    """
    )
    c.execute(
        """
    CREATE TABLE IF NOT EXISTS videos (
        video_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT,
        video_url TEXT,
        prompt TEXT,
        timestamp TEXT,
        likes INTEGER DEFAULT 0,
        FOREIGN KEY(user_id) REFERENCES users(user_id)
    )
    """
    )
    conn.commit()
    conn.close()


init_db()


# --- Models ---
class VideoIn(BaseModel):
    video_url: str
    prompt: str
    timestamp: Optional[str] = None


class VideoOut(VideoIn):
    video_id: int
    likes: int


class UserOut(BaseModel):
    user_id: str
    streak: int
    videos: List[VideoOut] = []


# --- Helpers ---
def connect():
    return sqlite3.connect(DB_PATH)


def get_user(user_id: str):
    conn = connect()
    c = conn.cursor()
    c.execute(
        "SELECT user_id, streak, last_claim FROM users WHERE user_id = ?", (user_id,)
    )
    row = c.fetchone()
    conn.close()
    return row


def get_user_videos(user_id: str):
    conn = connect()
    c = conn.cursor()
    c.execute(
        """
        SELECT video_id, video_url, prompt, timestamp, likes
        FROM videos WHERE user_id = ?
    """,
        (user_id,),
    )
    rows = c.fetchall()
    conn.close()
    return [
        VideoOut(video_id=r[0], video_url=r[1], prompt=r[2], timestamp=r[3], likes=r[4])
        for r in rows
    ]


# --- Routes ---
@app.post("/users/{user_id}/create")
def create_user(user_id: str):
    if get_user(user_id):
        raise HTTPException(status_code=400, detail="User already exists")
    conn = connect()
    c = conn.cursor()
    c.execute(
        "INSERT INTO users (user_id, streak, last_claim) VALUES (?, ?, ?)",
        (user_id, 0, None),
    )
    conn.commit()
    conn.close()
    return {"status": "created", "user_id": user_id}


@app.get("/users/{user_id}", response_model=UserOut)
def get_user_info(user_id: str):
    row = get_user(user_id)
    if not row:
        raise HTTPException(status_code=404, detail="User not found")
    videos = get_user_videos(user_id)
    return UserOut(user_id=row[0], streak=row[1], videos=videos)


@app.post("/users/{user_id}/videos")
def save_video(user_id: str, video: VideoIn):
    if not get_user(user_id):
        raise HTTPException(status_code=404, detail="User not found")
    ts = video.timestamp or datetime.utcnow().isoformat()
    conn = connect()
    c = conn.cursor()
    c.execute(
        """
        INSERT INTO videos (user_id, video_url, prompt, timestamp)
        VALUES (?, ?, ?, ?)
    """,
        (user_id, video.video_url, video.prompt, ts),
    )
    conn.commit()
    conn.close()
    return {"status": "saved", "user_id": user_id, "timestamp": ts}


@app.post("/videos/{video_id}/like")
def add_like(video_id: int):
    conn = connect()
    c = conn.cursor()
    # Increment likes
    c.execute("UPDATE videos SET likes = likes + 1 WHERE video_id = ?", (video_id,))
    if c.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Video not found")

    # Get creator
    c.execute("SELECT user_id, likes FROM videos WHERE video_id = ?", (video_id,))
    row = c.fetchone()
    user_id = row[0]
    total_likes = row[1] + 1  # after increment

    bonus_tokens = TOKENS_PER_LIKE

    conn.commit()
    conn.close()
    return {
        "status": "liked",
        "video_id": video_id,
        "creator_id": user_id,
        "bonus_tokens": bonus_tokens,
    }


@app.post("/users/{user_id}/streak/increment")
def increment_streak(user_id: str):
    row = get_user(user_id)
    if not row:
        raise HTTPException(status_code=404, detail="User not found")

    streak, last_claim = row[1], row[2]
    now = datetime.utcnow()
    incremented = False

    if last_claim:
        last_dt = datetime.fromisoformat(last_claim)
        diff_days = (now.date() - last_dt.date()).days

        if diff_days == 1:
            streak += 1
            incremented = True
        elif diff_days > 1:
            streak = 1
            incremented = True
        else:
            incremented = False
    else:
        streak = 1
        incremented = True

    # Bonus table (up to 7 days)
    bonus_tokens = TOKENS_PER_STREAK[min(streak - 1, 6)]

    # Save updates
    conn = connect()
    c = conn.cursor()
    c.execute(
        "UPDATE users SET streak = ?, last_claim = ? WHERE user_id = ?",
        (streak, now.isoformat(), user_id),
    )
    conn.commit()
    conn.close()

    return {
        "user_id": user_id,
        "incremented": incremented,
        "current_streak": streak,
        "bonus_tokens": bonus_tokens,
    }


@app.get("/videos/trending", response_model=List[VideoOut])
def trending_videos(limit: int = 10):
    """
    Returns most liked videos from the last 3 days, sorted by likes desc then timestamp desc.
    """
    since = (datetime.utcnow() - timedelta(days=3)).isoformat()
    conn = connect()
    c = conn.cursor()
    c.execute(
        """
        SELECT video_id, video_url, prompt, timestamp, likes
        FROM videos
        WHERE timestamp >= ?
        ORDER BY likes DESC, timestamp DESC
        LIMIT ?
    """,
        (since, limit),
    )
    rows = c.fetchall()
    conn.close()
    return [
        VideoOut(video_id=r[0], video_url=r[1], prompt=r[2], timestamp=r[3], likes=r[4])
        for r in rows
    ]
