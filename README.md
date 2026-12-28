# 🏮 MolBhav — The Indian Bazaar Bargaining Game

> *Can you out-haggle Chunnilal before his chai runs cold?*

[![Live Demo](https://img.shields.io/badge/Play%20Live-molbhav.embarko.app-FF6B35?style=for-the-badge&logo=vercel&logoColor=white)](https://molbhav.embarko.app)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-Backend-000000?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![SQLite](https://img.shields.io/badge/SQLite-Leaderboard-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://sqlite.org)
[![Gemini AI](https://img.shields.io/badge/Gemini%20AI-Chunnilal's%20Brain-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white)](https://ai.google.dev)

**MolBhav** is a fast-paced, mobile-first web game that recreates the chaotic art of Indian street-market bargaining. Step up to the counter, swipe open the shop shutter, and haggle over daily handcrafted items against **Chunnilal**—an expressive, AI-powered shopkeeper who reacts dynamically in Hinglish to every offer you make.

👉 **Play now (free, no signup):** [https://molbhav.embarko.app](https://molbhav.embarko.app)

---

## ✨ Features

* **🗓️ Daily Bazaar Item & Challenge Modes:** Everyone gets the same deterministic daily item (Jaipuri Brass Lantern, Kannauj Mitti Ittar, Kani Weave Stole, and 8 more) with a hidden floor price, plus Practice and Challenge modes.
* **🤖 Live Gemini AI Hinglish Roasts:** Chunnilal reacts dynamically to your offers, charm, and audacity—with a built-in curated Hinglish fallback engine (`lines.py`) so the game never breaks even offline.
* **🍵 Chai Patience Meter & 5-Round Tension:** Lowball him too hard and his chai drains fast. Hit zero patience and he kicks you out of the shop.
* **🃏 3 Tactical Special Moves (Once Per Game):**
  * **Walk Away:** Bluff that you're leaving—risky, but he might call you back with a massive price drop.
  * **Dusri Dukaan:** Name-drop the rival shop next door to slash the price at the cost of his temper.
  * **Tareef:** Butter him up to refill his chai glass and buy yourself breathing room.
* **🏆 25 Achievements (20 Visible + 5 Secret):** Unlock badges for clean sweeps, clutch saves, and hidden chaos *(hint: try offering him ₹1)*.
* **📊 Persistent Daily Leaderboard:** Compete on a 0–100 bargaining efficiency score stored in SQLite.
* **🎓 Interactive 3-Step Tutorial:** Built-in onboarding with skip and replay support so first-time players jump right in.

---

## 🛠️ Tech Stack

| Layer | Technology | Role |
| :--- | :--- | :--- |
| **Backend** | Python, Flask, Gunicorn | Game state machine, bargaining math, rate limiting, REST API |
| **AI Dialogue** | Google Gemini API (`ai_dialogue.py`) | Real-time Hinglish shopkeeper responses & mood/charm scoring |
| **Database** | SQLite (`molbhav.db`) | Persistent games table and daily leaderboard |
| **Frontend** | HTML5, CSS3, Vanilla JS (`static/index.html`) | Mobile-first bazaar UI, shutter animation, calculator input, audio effects |
| **Hosting** | Embarko (`embarko.ai`) | Zero-Dockerfile cloud deployment with persistent `DATA_DIR` & secrets |

---

## 📁 Project Structure

```text
molbhav/
├── app.py               # Flask server, bargaining logic, API routes & SQLite init
├── ai_dialogue.py       # Gemini AI integration for dynamic Hinglish responses
├── lines.py             # Curated Hinglish fallback dialogue bank
├── static/
│   └── index.html       # Complete mobile-first game UI, tutorial & achievements
├── requirements.txt     # Python dependencies (flask, gunicorn)
└── embarko.json         # Embarko app deployment metadata
```

---

## 🚀 The Full Build Journey

Building **MolBhav** for the Embarko Student Challenge (December 2026) was a sprint from a simple cultural idea to a live, full-stack AI game:

### 1. The Idea
Most daily web games are word puzzles or trivia. I wanted to build something unmistakably Indian, funny, and replayable—capturing the exact adrenaline of standing at a local market counter trying to figure out how low a shopkeeper will actually go without getting offended.

### 2. Designing the Bargaining Math
A good haggling game can't feel random. I designed a deterministic daily seed using SHA-256 so every player faces the same item and hidden floor price each day, paired with round-based decay factors, a 0–100 efficiency score, and high-risk/high-reward special moves (*Walk Away*, *Dusri Dukaan*, *Tareef*).

### 3. Giving Chunnilal a Personality
Static text gets repetitive fast, so I wired in **Gemini AI** (`ai_dialogue.py`) to react to both the offer amount and the player's optional message, adjusting Chunnilal's mood and patience dynamically. To guarantee 100% uptime even under rate limits, every game event cleanly falls back to a hand-written Hinglish dialogue bank (`lines.py`).

### 4. Polish, Tutorial & Secret Achievements
To make the game feel tactile on mobile, I added a swipe-up shop shutter, calculator-style offer input, screen-shake reactions, sound effects, a 3-step interactive tutorial (with skip/replay), and **25 achievements**—including 5 hidden ones like triggering Chunnilal's meltdown with a ₹1 offer.

### 5. Deploying Live on Embarko (and Squashing the 502 Bug)
Deploying a full-stack Flask + SQLite + AI app usually means wrestling with Dockerfiles and server configs. With **Embarko**, I deployed straight from GitHub Codespaces using a single command—no Dockerfile needed.

When the first cloud deploy hit a **`502 Bad Gateway` (container exit code 1)**, I dug into the Embarko status and logs API using my deploy token and traced the issue to cloud environment initialization. Fixing it came down to three clean changes in `app.py`:
1. Storing SQLite inside Embarko's persistent `DATA_DIR` (`os.makedirs(DATA_DIR, exist_ok=True)`).
2. Running `init_db()` at import time so it initializes cleanly under both `python app.py` and Gunicorn.
3. Binding dynamically to Embarko's `PORT` environment variable on `0.0.0.0`.

One redeploy later, `status` flipped to **`live`**—and **MolBhav** went online at [`molbhav.embarko.app`](https://molbhav.embarko.app).

---

## 💻 Run Locally

```bash
# 1. Clone the repository
git clone [https://github.com/tejasyadav963-boop/molbhav.git](https://github.com/tejasyadav963-boop/molbhav.git)
cd molbhav

# 2. Install dependencies
pip install -r requirements.txt

# 3. (Optional) Add your Gemini API key for live AI replies
export GEMINI_API_KEY="your_api_key_here"

# 4. Start the server
python app.py
```

Open `http://localhost:5000` in your browser and start haggling.

---

## 👤 Author

**Tejas Yadav** — 10th-grade builder & student developer from Lucknow, India.
* GitHub: [@tejasyadav963-boop](https://github.com/tejasyadav963-boop)
* Live App: [molbhav.embarko.app](https://molbhav.embarko.app)

Built and deployed for the Embarko Student Challenge · **#DeployWithEmbarko**
