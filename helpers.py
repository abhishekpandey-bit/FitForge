import sqlite3
from functools import wraps
from flask import redirect, session
from datetime import datetime, timedelta

DATABASE = "project.db"


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            username   TEXT    NOT NULL UNIQUE,
            hash       TEXT    NOT NULL,
            created_at TEXT    NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS exercises (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            name         TEXT    NOT NULL UNIQUE,
            muscle_group TEXT    NOT NULL
        );
        CREATE TABLE IF NOT EXISTS workouts (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER NOT NULL,
            workout_date TEXT    NOT NULL,
            notes        TEXT    DEFAULT '',
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS workout_sets (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            workout_id  INTEGER NOT NULL,
            exercise_id INTEGER NOT NULL,
            set_number  INTEGER NOT NULL DEFAULT 1,
            reps        INTEGER NOT NULL,
            weight      REAL    NOT NULL,
            FOREIGN KEY (workout_id)  REFERENCES workouts(id),
            FOREIGN KEY (exercise_id) REFERENCES exercises(id)
        );
        CREATE TABLE IF NOT EXISTS goals (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id       INTEGER NOT NULL,
            goal_type     TEXT    NOT NULL,
            target_value  REAL    NOT NULL,
            current_value REAL    NOT NULL DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS body_weight (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            weight_kg   REAL    NOT NULL,
            logged_date TEXT    NOT NULL,
            notes       TEXT    DEFAULT '',
            FOREIGN KEY (user_id) REFERENCES users(id),
            UNIQUE(user_id, logged_date)
        );
        CREATE TABLE IF NOT EXISTS nutrition_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            food_name   TEXT    NOT NULL,
            calories    REAL    NOT NULL DEFAULT 0,
            protein_g   REAL    NOT NULL DEFAULT 0,
            carbs_g     REAL    NOT NULL DEFAULT 0,
            fat_g       REAL    NOT NULL DEFAULT 0,
            meal_type   TEXT    NOT NULL DEFAULT 'Snack',
            log_date    TEXT    NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS weekly_plan (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id       INTEGER NOT NULL,
            day_of_week   TEXT    NOT NULL,
            exercise_id   INTEGER NOT NULL,
            planned_sets  INTEGER NOT NULL DEFAULT 3,
            planned_reps  TEXT    NOT NULL DEFAULT '8-12',
            notes         TEXT    DEFAULT '',
            FOREIGN KEY (user_id)     REFERENCES users(id),
            FOREIGN KEY (exercise_id) REFERENCES exercises(id)
        );
        CREATE TABLE IF NOT EXISTS progress_photos (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            filename    TEXT    NOT NULL,
            notes       TEXT    DEFAULT '',
            photo_date  TEXT    NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS reminder_settings (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id         INTEGER NOT NULL UNIQUE,
            email           TEXT    NOT NULL DEFAULT '',
            rest_after_days INTEGER NOT NULL DEFAULT 3,
            enabled         INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
    """)

    count = db.execute("SELECT COUNT(*) FROM exercises").fetchone()[0]
    if count == 0:
        default_exercises = [
            ("Bench Press", "Chest"), ("Incline Bench Press", "Chest"),
            ("Chest Fly", "Chest"), ("Push-ups", "Chest"),
            ("Pull-ups", "Back"), ("Barbell Row", "Back"),
            ("Lat Pulldown", "Back"), ("Seated Cable Row", "Back"),
            ("Deadlift", "Back"),
            ("Overhead Press", "Shoulders"), ("Lateral Raise", "Shoulders"),
            ("Front Raise", "Shoulders"), ("Face Pull", "Shoulders"),
            ("Squat", "Legs"), ("Leg Press", "Legs"),
            ("Romanian Deadlift", "Legs"), ("Leg Curl", "Legs"),
            ("Leg Extension", "Legs"), ("Calf Raise", "Legs"), ("Lunges", "Legs"),
            ("Barbell Curl", "Biceps"), ("Dumbbell Curl", "Biceps"),
            ("Hammer Curl", "Biceps"), ("Preacher Curl", "Biceps"),
            ("Tricep Pushdown", "Triceps"), ("Skull Crushers", "Triceps"),
            ("Overhead Tricep Extension", "Triceps"), ("Dips", "Triceps"),
            ("Plank", "Core"), ("Crunch", "Core"),
            ("Hanging Leg Raise", "Core"), ("Cable Crunch", "Core"),
        ]
        db.executemany("INSERT INTO exercises (name, muscle_group) VALUES (?, ?)", default_exercises)

    db.commit()
    db.close()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("user_id"):
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated


def get_user_stats(db, user_id):
    total_workouts = db.execute(
        "SELECT COUNT(*) as cnt FROM workouts WHERE user_id = ?", (user_id,)
    ).fetchone()["cnt"]

    vol = db.execute("""
        SELECT SUM(ws.reps * ws.weight) as total
        FROM workout_sets ws JOIN workouts w ON w.id = ws.workout_id
        WHERE w.user_id = ?
    """, (user_id,)).fetchone()["total"] or 0

    prs = db.execute("""
        SELECT e.name, MAX(ws.weight) as pr
        FROM workout_sets ws JOIN exercises e ON e.id = ws.exercise_id
        JOIN workouts w ON w.id = ws.workout_id
        WHERE w.user_id = ? GROUP BY ws.exercise_id ORDER BY pr DESC LIMIT 5
    """, (user_id,)).fetchall()

    workout_dates = db.execute("""
        SELECT DISTINCT workout_date FROM workouts
        WHERE user_id = ? ORDER BY workout_date DESC
    """, (user_id,)).fetchall()
    streak = _calculate_streak([r["workout_date"] for r in workout_dates])

    week_start = (datetime.now() - timedelta(days=datetime.now().weekday())).strftime("%Y-%m-%d")
    this_week = db.execute(
        "SELECT COUNT(*) as cnt FROM workouts WHERE user_id = ? AND workout_date >= ?",
        (user_id, week_start),
    ).fetchone()["cnt"]

    fav = db.execute("""
        SELECT e.muscle_group, COUNT(ws.id) as cnt
        FROM workout_sets ws JOIN exercises e ON e.id = ws.exercise_id
        JOIN workouts w ON w.id = ws.workout_id
        WHERE w.user_id = ? GROUP BY e.muscle_group ORDER BY cnt DESC LIMIT 1
    """, (user_id,)).fetchone()

    return {
        "total_workouts": total_workouts,
        "total_volume": round(vol, 1),
        "prs": prs,
        "streak": streak,
        "this_week": this_week,
        "favorite_muscle": fav["muscle_group"] if fav else "—",
    }


def _calculate_streak(date_strings):
    if not date_strings:
        return 0
    dates = sorted(set(date_strings), reverse=True)
    today = datetime.now().date()
    streak = 0
    expected = today
    for ds in dates:
        d = datetime.strptime(ds, "%Y-%m-%d").date()
        if d == expected:
            streak += 1
            expected -= timedelta(days=1)
        elif d == today - timedelta(days=1) and streak == 0:
            streak += 1
            expected = d - timedelta(days=1)
        else:
            break
    return streak


def get_suggestions(db, user_id):
    suggestions = []
    workout_dates = db.execute("""
        SELECT DISTINCT workout_date FROM workouts
        WHERE user_id = ? ORDER BY workout_date DESC
    """, (user_id,)).fetchall()
    streak = _calculate_streak([r["workout_date"] for r in workout_dates])

    if streak >= 4:
        suggestions.append({
            "type": "warning", "icon": "🛌",
            "message": f"You've worked out {streak} days in a row. Consider taking a rest day — recovery is where muscles grow!"
        })

    recent_exercises = db.execute("""
        SELECT e.id, e.name, ws.weight, ws.reps, w.workout_date
        FROM workout_sets ws JOIN exercises e ON e.id = ws.exercise_id
        JOIN workouts w ON w.id = ws.workout_id
        WHERE w.user_id = ? ORDER BY w.workout_date DESC
    """, (user_id,)).fetchall()

    from collections import defaultdict
    ex_history = defaultdict(list)
    for row in recent_exercises:
        ex_history[row["id"]].append({
            "name": row["name"], "weight": row["weight"],
            "reps": row["reps"], "date": row["workout_date"],
        })

    for ex_id, sessions in ex_history.items():
        if len(sessions) >= 3:
            last3 = sessions[:3]
            if all(s["reps"] >= 10 for s in last3):
                weights = [s["weight"] for s in last3]
                if max(weights) == min(weights) and weights[0] > 0:
                    suggested = round(weights[0] * 1.05, 1)
                    suggestions.append({
                        "type": "success", "icon": "📈",
                        "message": f"Progressive overload opportunity! You've hit 10+ reps on {last3[0]['name']} for 3 sessions at {weights[0]}kg. Try {suggested}kg next time."
                    })
                    if len(suggestions) >= 5:
                        break

    for ex_id, sessions in ex_history.items():
        if len(sessions) >= 5:
            last5 = [s["weight"] for s in sessions[:5]]
            if max(last5) == min(last5) and last5[0] > 0:
                suggestions.append({
                    "type": "info", "icon": "⚠️",
                    "message": f"Plateau detected on {sessions[0]['name']}! You've used {last5[0]}kg for 5+ sessions. Consider adding weight or changing rep ranges."
                })
                if len(suggestions) >= 5:
                    break

    muscle_counts = db.execute("""
        SELECT e.muscle_group, COUNT(ws.id) as cnt
        FROM workout_sets ws JOIN exercises e ON e.id = ws.exercise_id
        JOIN workouts w ON w.id = ws.workout_id WHERE w.user_id = ?
        GROUP BY e.muscle_group
    """, (user_id,)).fetchall()
    if muscle_counts:
        counts = {r["muscle_group"]: r["cnt"] for r in muscle_counts}
        total = sum(counts.values())
        for muscle, cnt in counts.items():
            if (cnt / total) < 0.05 and total > 20:
                suggestions.append({
                    "type": "warning", "icon": "⚖️",
                    "message": f"Imbalance detected: {muscle} only makes up {round(cnt/total*100)}% of your training. Add more {muscle} work."
                })

    if workout_dates:
        last_date = datetime.strptime(workout_dates[0]["workout_date"], "%Y-%m-%d").date()
        days_off = (datetime.now().date() - last_date).days
        if days_off >= 3:
            suggestions.append({
                "type": "info", "icon": "💡",
                "message": f"It's been {days_off} days since your last workout. Consistency is key — even a short session counts!"
            })

    if not suggestions:
        suggestions.append({
            "type": "success", "icon": "🎯",
            "message": "You're on track! Keep logging workouts consistently to unlock personalized suggestions."
        })

    return suggestions[:5]
