import hashlib
import math
import os
import random
import sqlite3
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from flask import Flask, jsonify, request, send_from_directory
from lines import pick_line
from ai_dialogue import get_ai_dialogue

app = Flask(__name__, static_folder="static")

DATA_DIR = os.environ.get("DATA_DIR", ".")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "molbhav.db")

RATE_LIMIT_WINDOW = 60
RATE_LIMIT_MAX = 40
_ip_hits = defaultdict(list)

def is_rate_limited(ip: str) -> bool:
    now = time.time()
    hits = [t for t in _ip_hits[ip] if now - t < RATE_LIMIT_WINDOW]
    _ip_hits[ip] = hits
    if len(hits) >= RATE_LIMIT_MAX:
        return True
    _ip_hits[ip].append(now)
    return False

DAILY_ITEMS = [
    {"id": "brass-lantern", "name": "Jaipuri Brass Lantern", "emoji": "🏮", "start": 1200},
    {"id": "jooti-pair", "name": "Embroidered Mojari Jooti", "emoji": "🥿", "start": 950},
    {"id": "chai-kettle", "name": "Hand-Painted Chai Kettle", "emoji": "🫖", "start": 850},
    {"id": "jhumka-set", "name": "Oxidised Silver Jhumkas", "emoji": "💎", "start": 600},
    {"id": "pashmina-stole", "name": "Kani Weave Winter Stole", "emoji": "🧣", "start": 1800},
    {"id": "tabla-mini", "name": "Mini Acoustic Tabla Set", "emoji": "🥁", "start": 2400},
    {"id": "ittar-bottle", "name": "Kannauj Mitti Ittar", "emoji": "🧪", "start": 750},
    {"id": "terracotta-vase", "name": "Terracotta Folk Vase", "emoji": "🏺", "start": 1100},
    {"id": "wooden-chess", "name": "Sheesham Carved Chess", "emoji": "♟️", "start": 1600},
    {"id": "mirror-bag", "name": "Kutch Mirrorwork Jhola", "emoji": "👜", "start": 900},
    {"id": "copper-bottle", "name": "Hammered Copper Bottle", "emoji": "🍶", "start": 1050},
]

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS games (
                id TEXT PRIMARY KEY,
                mode TEXT NOT NULL,
                day_key TEXT NOT NULL,
                item_id TEXT NOT NULL,
                item_name TEXT NOT NULL,
                item_emoji TEXT NOT NULL,
                start_price INTEGER NOT NULL,
                floor_price INTEGER NOT NULL,
                current_price INTEGER NOT NULL,
                round INTEGER NOT NULL DEFAULT 1,
                patience INTEGER NOT NULL DEFAULT 100,
                used_walk_away INTEGER NOT NULL DEFAULT 0,
                used_dusri_dukaan INTEGER NOT NULL DEFAULT 0,
                used_tareef INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'playing',
                final_price INTEGER,
                score INTEGER,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS leaderboard (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                day_key TEXT NOT NULL,
                nickname TEXT NOT NULL,
                item_name TEXT NOT NULL,
                final_price INTEGER NOT NULL,
                score INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

# Initialize DB on import so both `python app.py` and Gunicorn work
init_db()

def today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")

def get_daily_item(day_key: str):
    seed = int(hashlib.sha256(f"molbhav-{day_key}".encode()).hexdigest(), 16)
    item = DAILY_ITEMS[seed % len(DAILY_ITEMS)]
    floor_pct = 0.35 + ((seed // 17) % 21) / 100.0
    floor_price = int(round((item["start"] * floor_pct) / 10.0) * 10)
    return item, floor_price

def get_item_by_id(item_id: str):
    for it in DAILY_ITEMS:
        if it["id"] == item_id:
            seed = int(hashlib.sha256(f"molbhav-{today_key()}-{item_id}".encode()).hexdigest(), 16)
            floor_pct = 0.35 + ((seed // 13) % 21) / 100.0
            floor_price = int(round((it["start"] * floor_pct) / 10.0) * 10)
            return it, floor_price
    return None, None

def get_practice_item(exclude_id: str):
    pool = [i for i in DAILY_ITEMS if i["id"] != exclude_id]
    item = random.choice(pool)
    floor_pct = random.uniform(0.35, 0.55)
    floor_price = int(round((item["start"] * floor_pct) / 10.0) * 10)
    return item, floor_price

def calc_score(start_price: int, final_price: int, floor_price: int) -> int:
    if start_price <= floor_price:
        return 0
    raw = ((start_price - final_price) / (start_price - floor_price)) * 100.0
    return max(0, min(100, int(round(raw))))

def public_state(row, reply: str, mood: str):
    return {
        "gameId": row["id"],
        "mode": row["mode"],
        "dayKey": row["day_key"],
        "item": {
            "id": row["item_id"],
            "name": row["item_name"],
            "emoji": row["item_emoji"],
        },
        "startPrice": row["start_price"],
        "currentPrice": row["current_price"],
        "round": row["round"],
        "maxRounds": 5,
        "patience": row["patience"],
        "moves": {
            "walkAway": not bool(row["used_walk_away"]),
            "dusriDukaan": not bool(row["used_dusri_dukaan"]),
            "tareef": not bool(row["used_tareef"]),
        },
        "status": row["status"],
        "finalPrice": row["final_price"],
        "score": row["score"],
        "reply": reply,
        "mood": mood,
    }

@app.before_request
def check_rate_limit():
    if request.path.startswith("/api/"):
        ip = request.headers.get("X-Forwarded-For", request.remote_addr or "local").split(",")[0].strip()
        if is_rate_limited(ip):
            return jsonify({"error": "Thoda ruk jao bhaiya! Too many requests."}), 429

@app.route("/")
def index():
    return send_from_directory("static", "index.html")

@app.route("/api/items")
def list_items():
    return jsonify(DAILY_ITEMS)

@app.route("/api/start", methods=["POST"])
def start_game():
    data = request.get_json(silent=True) or {}
    mode = "practice" if data.get("mode") == "practice" else "daily"
    req_item_id = data.get("itemId")
    day = today_key()
    daily_item, daily_floor = get_daily_item(day)

    if req_item_id:
        item, floor_price = get_item_by_id(req_item_id)
        if not item:
            item, floor_price = daily_item, daily_floor
        mode = "challenge" if item["id"] != daily_item["id"] else "daily"
    elif mode == "daily":
        item, floor_price = daily_item, daily_floor
    else:
        item, floor_price = get_practice_item(daily_item["id"])

    game_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        conn.execute("""
            INSERT INTO games (
                id, mode, day_key, item_id, item_name, item_emoji,
                start_price, floor_price, current_price, round, patience, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 100, ?)
        """, (
            game_id, mode, day, item["id"], item["name"], item["emoji"],
            item["start"], floor_price, item["start"], now
        ))
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()

    return jsonify(public_state(row, pick_line("welcoming"), "welcoming"))

@app.route("/api/offer", methods=["POST"])
def make_offer():
    data = request.get_json(silent=True) or {}
    game_id = data.get("gameId")
    player_msg = str(data.get("message", ""))[:60]
    try:
        offer = int(data.get("offer", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Valid integer offer required"}), 400

    if offer <= 0:
        return jsonify({"error": "Offer must be greater than 0"}), 400

    with get_db() as conn:
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Game not found"}), 404
        if row["status"] != "playing":
            return jsonify({"error": "Game is not accepting offers"}), 400

        S = row["start_price"]
        F = row["floor_price"]
        curr = row["current_price"]
        rnd = row["round"]
        patience = row["patience"]

        if offer >= curr or (offer >= F and offer >= curr * 0.90):
            final_price = min(offer, curr) if offer >= curr else offer
            score = calc_score(S, final_price, F)
            reply, _, _ = get_ai_dialogue(
                "sold", row["item_name"], offer, final_price, rnd,
                player_msg, pick_line("sold"), "delighted"
            )
            conn.execute(
                "UPDATE games SET status='won', final_price=?, score=?, current_price=? WHERE id=?",
                (final_price, score, final_price, game_id),
            )
            row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
            return jsonify(public_state(row, reply, "delighted"))

        if offer < F * 0.60:
            patience = max(0, patience - 35)
            nudge = max(0, int((curr - F) * 0.05))
            new_price = max(F, curr - nudge)
            event = "insulted_lowball"
            fallback_mood = "offended"
            fallback_reply = pick_line("insulted")
        else:
            step_factors = {1: 0.45, 2: 0.35, 3: 0.28, 4: 0.22, 5: 0.16}
            factor = step_factors.get(rnd, 0.15)
            target = max(offer, F)
            drop = int(math.floor((curr - target) * factor))
            new_price = max(F, curr - max(10, drop) if curr > F else F)
            patience = max(0, patience - random.randint(12, 18))
            event = "counter_offer"
            fallback_mood = "suspicious" if rnd <= 2 else "crying"
            fallback_reply = pick_line("counter_early" if rnd <= 2 else "counter_late")

        reply, mood, charm = get_ai_dialogue(
            event, row["item_name"], offer, new_price, rnd,
            player_msg, fallback_reply, fallback_mood
        )
        patience = max(0, min(100, patience + int(round(charm * 6))))

        if patience <= 0:
            conn.execute(
                "UPDATE games SET status='lost', patience=0, current_price=? WHERE id=?",
                (new_price, game_id),
            )
            row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
            return jsonify(public_state(row, pick_line("chai_empty"), "offended"))

        if rnd >= 5:
            conn.execute(
                "UPDATE games SET status='take_it_or_leave_it', patience=?, current_price=? WHERE id=?",
                (patience, new_price, game_id),
            )
            row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
            return jsonify(public_state(row, pick_line("round5_final"), "defeated"))

        conn.execute(
            "UPDATE games SET round=?, patience=?, current_price=? WHERE id=?",
            (rnd + 1, patience, new_price, game_id),
        )
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        return jsonify(public_state(row, reply, mood))

@app.route("/api/special", methods=["POST"])
def special_move():
    data = request.get_json(silent=True) or {}
    game_id = data.get("gameId")
    move = data.get("move")

    with get_db() as conn:
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Game not found"}), 404
        if row["status"] != "playing":
            return jsonify({"error": "Cannot use special move right now"}), 400

        F = row["floor_price"]
        curr = row["current_price"]
        rnd = row["round"]
        patience = row["patience"]

        if move == "walk_away":
            if row["used_walk_away"]:
                return jsonify({"error": "Walk Away already used"}), 400
            callback_chance = min(0.85, 0.25 + rnd * 0.12)
            if random.random() < callback_chance and patience > 15:
                drop = max(10, int((curr - F) * 0.35))
                new_price = max(F, curr - drop)
                conn.execute(
                    "UPDATE games SET used_walk_away=1, current_price=? WHERE id=?",
                    (new_price, game_id),
                )
                row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
                return jsonify(public_state(row, pick_line("walk_away_callback"), "crying"))
            else:
                conn.execute(
                    "UPDATE games SET used_walk_away=1, status='lost' WHERE id=?",
                    (game_id,),
                )
                row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
                return jsonify(public_state(row, pick_line("walk_away_letgo"), "offended"))

        elif move == "dusri_dukaan":
            if row["used_dusri_dukaan"]:
                return jsonify({"error": "Dusri Dukaan already used"}), 400
            patience = max(0, patience - 28)
            drop = max(10, int((curr - F) * 0.40))
            new_price = max(F, curr - drop)
            if patience <= 0:
                conn.execute(
                    "UPDATE games SET used_dusri_dukaan=1, patience=0, status='lost' WHERE id=?",
                    (game_id,),
                )
                row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
                return jsonify(public_state(row, pick_line("chai_empty"), "offended"))
            conn.execute(
                "UPDATE games SET used_dusri_dukaan=1, patience=?, current_price=? WHERE id=?",
                (patience, new_price, game_id),
            )
            row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
            return jsonify(public_state(row, pick_line("dusri_dukaan"), "offended"))

        elif move == "tareef":
            if row["used_tareef"]:
                return jsonify({"error": "Tareef already used"}), 400
            patience = min(100, patience + 25)
            conn.execute(
                "UPDATE games SET used_tareef=1, patience=? WHERE id=?",
                (patience, game_id),
            )
            row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
            return jsonify(public_state(row, pick_line("tareef"), "delighted"))

        return jsonify({"error": "Unknown move"}), 400

@app.route("/api/decision", methods=["POST"])
def decision():
    data = request.get_json(silent=True) or {}
    game_id = data.get("gameId")
    action = data.get("action")

    with get_db() as conn:
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Game not found"}), 404
        if row["status"] not in ("playing", "take_it_or_leave_it"):
            return jsonify({"error": "Game already finished"}), 400

        if action == "accept":
            score = calc_score(row["start_price"], row["current_price"], row["floor_price"])
            conn.execute(
                "UPDATE games SET status='won', final_price=?, score=? WHERE id=?",
                (row["current_price"], score, game_id),
            )
            row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
            return jsonify(public_state(row, pick_line("sold"), "delighted"))
        else:
            conn.execute("UPDATE games SET status='lost' WHERE id=?", (game_id,))
            row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
            return jsonify(public_state(row, pick_line("walk_away_letgo"), "defeated"))

@app.route("/api/leaderboard", methods=["GET", "POST"])
def leaderboard():
    day = today_key()
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        game_id = data.get("gameId")
        nickname = "".join(c for c in str(data.get("nickname", "Grahak")).strip()[:16] if c.isprintable()) or "Grahak"
        with get_db() as conn:
            row = conn.execute("SELECT * FROM games WHERE id = ? AND status = 'won'", (game_id,)).fetchone()
            if not row:
                return jsonify({"error": "Valid won game required"}), 400
            conn.execute("""
                INSERT INTO leaderboard (day_key, nickname, item_name, final_price, score, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (day, nickname, row["item_name"], row["final_price"], row["score"], datetime.now(timezone.utc).isoformat()))
        return jsonify({"ok": True})

    with get_db() as conn:
        rows = conn.execute("""
            SELECT nickname, item_name, final_price, score
            FROM leaderboard WHERE day_key = ?
            ORDER BY score DESC, final_price ASC LIMIT 20
        """, (day,)).fetchall()
    return jsonify([dict(r) for r in rows])

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)