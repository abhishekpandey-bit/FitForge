# ⚡ FitForge — CS50 Final Project

**A full-stack Gym Progress Tracker + Smart Workout Suggestion web app**

Built with: Python · Flask · SQLite · Bootstrap 5 · Chart.js · JavaScript

---

## 📁 Project Structure

```
fitforge/
│
├── app.py              ← Flask app: all routes & logic
├── helpers.py          ← DB init, login decorator, stats, suggestions
├── requirements.txt    ← Python dependencies
├── project.db          ← SQLite database (auto-created on first run)
│
├── templates/
│   ├── layout.html     ← Base template (navbar, flash, footer)
│   ├── index.html      ← Landing page (hero + features)
│   ├── login.html      ← Login form
│   ├── register.html   ← Registration form
│   ├── dashboard.html  ← Main dashboard (stats, suggestions, recent)
│   ├── add_workout.html← Workout logger & editor
│   ├── history.html    ← Full workout history with filters
│   ├── stats.html      ← Chart.js progress charts
│   └── profile.html    ← Profile, goals, password change
│
├── static/
│   ├── styles.css      ← Dark athletic theme, all custom styles
│   ├── script.js       ← Global JS (password toggle, alerts, etc.)
│   └── charts.js       ← Chart.js builders (progression, volume, etc.)
│
└── README.md
```

---

## 🚀 Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the app

```bash
flask run
```

Or directly:

```bash
python app.py
```

### 3. Open in browser

```
http://127.0.0.1:5000
```

The SQLite database (`project.db`) and 32 default exercises are created automatically on first launch.

---

## 🔑 Features

| Feature | Description |
|---|---|
| **Authentication** | Register, login, logout with Werkzeug password hashing |
| **Dashboard** | Total workouts, volume, streak, PRs, smart suggestions |
| **Workout Logger** | Dynamic set builder — add/remove sets, pick exercises |
| **Edit & Delete** | Full CRUD on workouts |
| **History** | Filter by exercise, sort by date |
| **Progress Charts** | Weight progression, weekly volume, muscle split, frequency |
| **Smart Suggestions** | Progressive overload nudges, plateau detection, rest day warnings, imbalance detection |
| **Goals** | Add/remove personal fitness goals |
| **Password Change** | Secure password update in profile |

---

## 🧠 Smart Suggestions Logic (no ML)

The suggestion engine in `helpers.py` uses pure Python rules:

1. **Rest day** — streak ≥ 4 days → recommend recovery
2. **Progressive overload** — last 3 sets ≥ 10 reps at same weight → suggest +5% weight
3. **Plateau detected** — same weight used for 5+ sessions → suggest variation
4. **Muscle imbalance** — a muscle group < 5% of total training → flag it
5. **Consistency** — no workout for 3+ days → gentle reminder

---

## 🗄️ Database Schema

```sql
users       (id, username, hash, created_at)
exercises   (id, name, muscle_group)
workouts    (id, user_id, workout_date, notes)
workout_sets(id, workout_id, exercise_id, set_number, reps, weight)
goals       (id, user_id, goal_type, target_value, current_value)
```

---

## 🛠️ Tech Stack

- **Backend**: Python 3, Flask 3, Flask-Session, Werkzeug
- **Database**: SQLite3 (via `sqlite3` stdlib)
- **Frontend**: HTML5, Jinja2, Bootstrap 5, Bootstrap Icons
- **Charts**: Chart.js 4
- **Fonts**: Bebas Neue (display), DM Sans (body)

---

## 📋 CS50 Requirements Checklist

- [x] Uses Python + Flask
- [x] Uses SQLite database
- [x] Uses HTML/CSS/JavaScript
- [x] Authentication with session management
- [x] Password hashing (Werkzeug)
- [x] Multiple routes with GET & POST
- [x] Jinja2 templating
- [x] CRUD operations
- [x] Responsive Bootstrap UI
- [x] JavaScript for interactivity
- [x] Chart.js for data visualization
- [x] Original project concept

---

*Built for CS50 Final Project — 2024*
