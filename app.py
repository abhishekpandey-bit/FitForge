import os
import io
import sqlite3
from flask import Flask, flash, redirect, render_template, request, session, jsonify, send_file, Response
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
from helpers import login_required, get_db, init_db, get_suggestions, get_user_stats
from pdf_export import generate_history_pdf

app = Flask(__name__)

# Custom Jinja filter: enumerate
app.jinja_env.globals["enumerate"] = enumerate
app.secret_key = "fitforge_secret_key_change_in_production"
app.config["SESSION_PERMANENT"] = False
app.config["UPLOAD_FOLDER"] = os.path.join("static", "uploads")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024  # 8MB max upload
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

with app.app_context():
    init_db()


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ─────────────────────────────────────────────
#  INDEX
# ─────────────────────────────────────────────
@app.route("/")
def index():
    if session.get("user_id"):
        return redirect("/dashboard")
    return render_template("index.html")


# ─────────────────────────────────────────────
#  REGISTER
# ─────────────────────────────────────────────
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirmation = request.form.get("confirmation", "")
        if not username:
            flash("Username is required.", "danger"); return render_template("register.html")
        if not password:
            flash("Password is required.", "danger"); return render_template("register.html")
        if password != confirmation:
            flash("Passwords do not match.", "danger"); return render_template("register.html")
        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger"); return render_template("register.html")
        db = get_db()
        if db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone():
            flash("Username already taken.", "danger"); return render_template("register.html")
        db.execute("INSERT INTO users (username, hash) VALUES (?, ?)", (username, generate_password_hash(password)))
        db.commit()
        user = db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        session["user_id"] = user["id"]
        session["username"] = username
        flash("Account created! Welcome to FitForge 💪", "success")
        return redirect("/dashboard")
    return render_template("register.html")


# ─────────────────────────────────────────────
#  LOGIN
# ─────────────────────────────────────────────
@app.route("/login", methods=["GET", "POST"])
def login():
    session.clear()
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or not password:
            flash("Username and password required.", "danger"); return render_template("login.html")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if not user or not check_password_hash(user["hash"], password):
            flash("Invalid username or password.", "danger"); return render_template("login.html")
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        flash(f"Welcome back, {username}! 🔥", "success")
        return redirect("/dashboard")
    return render_template("login.html")


# ─────────────────────────────────────────────
#  LOGOUT
# ─────────────────────────────────────────────
@app.route("/logout")
def logout():
    session.clear()
    flash("You've been logged out.", "info")
    return redirect("/")


# ─────────────────────────────────────────────
#  DASHBOARD
# ─────────────────────────────────────────────
@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    uid = session["user_id"]
    stats = get_user_stats(db, uid)
    suggestions = get_suggestions(db, uid)
    recent = db.execute("""
        SELECT w.id, w.workout_date, w.notes,
               COUNT(DISTINCT ws.exercise_id) as exercise_count,
               SUM(ws.reps * ws.weight) as volume
        FROM workouts w
        LEFT JOIN workout_sets ws ON ws.workout_id = w.id
        WHERE w.user_id = ?
        GROUP BY w.id ORDER BY w.workout_date DESC LIMIT 5
    """, (uid,)).fetchall()

    # Latest body weight
    latest_weight = db.execute(
        "SELECT weight_kg, logged_date FROM body_weight WHERE user_id = ? ORDER BY logged_date DESC LIMIT 1",
        (uid,)
    ).fetchone()

    # Today's nutrition summary
    today = datetime.now().strftime("%Y-%m-%d")
    nutrition_today = db.execute("""
        SELECT SUM(calories) as cal, SUM(protein_g) as prot,
               SUM(carbs_g) as carbs, SUM(fat_g) as fat
        FROM nutrition_log WHERE user_id = ? AND log_date = ?
    """, (uid, today)).fetchone()

    return render_template("dashboard.html", stats=stats, suggestions=suggestions,
                           recent=recent, latest_weight=latest_weight,
                           nutrition_today=nutrition_today)


# ─────────────────────────────────────────────
#  ADD WORKOUT
# ─────────────────────────────────────────────
@app.route("/add_workout", methods=["GET", "POST"])
@login_required
def add_workout():
    db = get_db()
    exercises = db.execute("SELECT * FROM exercises ORDER BY muscle_group, name").fetchall()
    if request.method == "POST":
        workout_date = request.form.get("workout_date")
        notes = request.form.get("notes", "").strip()
        if not workout_date:
            flash("Workout date is required.", "danger")
            return render_template("add_workout.html", exercises=exercises)
        uid = session["user_id"]
        db.execute("INSERT INTO workouts (user_id, workout_date, notes) VALUES (?, ?, ?)", (uid, workout_date, notes))
        db.commit()
        workout_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        exercise_ids = request.form.getlist("exercise_id[]")
        set_numbers  = request.form.getlist("set_number[]")
        reps_list    = request.form.getlist("reps[]")
        weights      = request.form.getlist("weight[]")
        for i in range(len(exercise_ids)):
            if exercise_ids[i] and reps_list[i] and weights[i]:
                db.execute(
                    "INSERT INTO workout_sets (workout_id, exercise_id, set_number, reps, weight) VALUES (?, ?, ?, ?, ?)",
                    (workout_id, exercise_ids[i], set_numbers[i], reps_list[i], weights[i]),
                )
        db.commit()
        flash("Workout logged successfully! 💪", "success")
        return redirect("/history")
    today = datetime.now().strftime("%Y-%m-%d")
    return render_template("add_workout.html", exercises=exercises, today=today)


# ─────────────────────────────────────────────
#  EDIT WORKOUT
# ─────────────────────────────────────────────
@app.route("/edit_workout/<int:workout_id>", methods=["GET", "POST"])
@login_required
def edit_workout(workout_id):
    db = get_db()
    uid = session["user_id"]
    workout = db.execute("SELECT * FROM workouts WHERE id = ? AND user_id = ?", (workout_id, uid)).fetchone()
    if not workout:
        flash("Workout not found.", "danger"); return redirect("/history")
    exercises = db.execute("SELECT * FROM exercises ORDER BY muscle_group, name").fetchall()
    if request.method == "POST":
        db.execute("UPDATE workouts SET workout_date = ?, notes = ? WHERE id = ?",
                   (request.form.get("workout_date"), request.form.get("notes", "").strip(), workout_id))
        db.execute("DELETE FROM workout_sets WHERE workout_id = ?", (workout_id,))
        exercise_ids = request.form.getlist("exercise_id[]")
        set_numbers  = request.form.getlist("set_number[]")
        reps_list    = request.form.getlist("reps[]")
        weights      = request.form.getlist("weight[]")
        for i in range(len(exercise_ids)):
            if exercise_ids[i] and reps_list[i] and weights[i]:
                db.execute(
                    "INSERT INTO workout_sets (workout_id, exercise_id, set_number, reps, weight) VALUES (?, ?, ?, ?, ?)",
                    (workout_id, exercise_ids[i], set_numbers[i], reps_list[i], weights[i]),
                )
        db.commit()
        flash("Workout updated!", "success"); return redirect("/history")
    sets = db.execute("""
        SELECT ws.*, e.name as exercise_name, e.muscle_group
        FROM workout_sets ws JOIN exercises e ON e.id = ws.exercise_id
        WHERE ws.workout_id = ? ORDER BY ws.set_number
    """, (workout_id,)).fetchall()
    return render_template("add_workout.html", exercises=exercises, workout=workout, sets=sets, editing=True)


# ─────────────────────────────────────────────
#  DELETE WORKOUT
# ─────────────────────────────────────────────
@app.route("/delete_workout/<int:workout_id>", methods=["POST"])
@login_required
def delete_workout(workout_id):
    db = get_db()
    uid = session["user_id"]
    db.execute("DELETE FROM workout_sets WHERE workout_id = ?", (workout_id,))
    db.execute("DELETE FROM workouts WHERE id = ? AND user_id = ?", (workout_id, uid))
    db.commit()
    flash("Workout deleted.", "info")
    return redirect("/history")


# ─────────────────────────────────────────────
#  WORKOUT HISTORY
# ─────────────────────────────────────────────
@app.route("/history")
@login_required
def history():
    db = get_db()
    uid = session["user_id"]
    filter_exercise = request.args.get("exercise", "")
    sort = request.args.get("sort", "desc")
    order = "ASC" if sort == "asc" else "DESC"
    query = """
        SELECT w.id, w.workout_date, w.notes,
               GROUP_CONCAT(DISTINCT e.name) as exercises,
               SUM(ws.reps * ws.weight) as volume,
               COUNT(DISTINCT ws.exercise_id) as exercise_count,
               SUM(ws.reps) as total_reps
        FROM workouts w
        LEFT JOIN workout_sets ws ON ws.workout_id = w.id
        LEFT JOIN exercises e ON e.id = ws.exercise_id
        WHERE w.user_id = ?
    """
    params = [uid]
    if filter_exercise:
        query += " AND e.name LIKE ?"
        params.append(f"%{filter_exercise}%")
    query += f" GROUP BY w.id ORDER BY w.workout_date {order}"
    workouts = db.execute(query, params).fetchall()
    all_exercises = db.execute("SELECT DISTINCT name FROM exercises ORDER BY name").fetchall()
    return render_template("history.html", workouts=workouts,
                           all_exercises=all_exercises, filter_exercise=filter_exercise, sort=sort)


# ─────────────────────────────────────────────
#  EXPORT HISTORY AS PDF
# ─────────────────────────────────────────────
@app.route("/export_pdf")
@login_required
def export_pdf():
    db = get_db()
    uid = session["user_id"]
    workouts = db.execute("""
        SELECT w.id, w.workout_date, w.notes,
               GROUP_CONCAT(DISTINCT e.name) as exercises,
               SUM(ws.reps * ws.weight) as volume,
               COUNT(DISTINCT ws.exercise_id) as exercise_count
        FROM workouts w
        LEFT JOIN workout_sets ws ON ws.workout_id = w.id
        LEFT JOIN exercises e ON e.id = ws.exercise_id
        WHERE w.user_id = ?
        GROUP BY w.id ORDER BY w.workout_date DESC
    """, (uid,)).fetchall()
    pdf_bytes = generate_history_pdf(session["username"], [dict(w) for w in workouts])
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"fitforge_history_{datetime.now().strftime('%Y%m%d')}.pdf"
    )


# ─────────────────────────────────────────────
#  STATS / PROGRESS
# ─────────────────────────────────────────────
@app.route("/stats")
@login_required
def stats():
    db = get_db()
    uid = session["user_id"]
    exercises_done = db.execute("""
        SELECT DISTINCT e.id, e.name, e.muscle_group
        FROM workout_sets ws JOIN exercises e ON e.id = ws.exercise_id
        JOIN workouts w ON w.id = ws.workout_id WHERE w.user_id = ? ORDER BY e.name
    """, (uid,)).fetchall()
    eight_weeks_ago = (datetime.now() - timedelta(weeks=8)).strftime("%Y-%m-%d")
    weekly_volume = db.execute("""
        SELECT strftime('%Y-W%W', w.workout_date) as week, SUM(ws.reps * ws.weight) as volume
        FROM workouts w JOIN workout_sets ws ON ws.workout_id = w.id
        WHERE w.user_id = ? AND w.workout_date >= ? GROUP BY week ORDER BY week
    """, (uid, eight_weeks_ago)).fetchall()
    muscle_dist = db.execute("""
        SELECT e.muscle_group, COUNT(ws.id) as total_sets
        FROM workout_sets ws JOIN exercises e ON e.id = ws.exercise_id
        JOIN workouts w ON w.id = ws.workout_id WHERE w.user_id = ? GROUP BY e.muscle_group
    """, (uid,)).fetchall()
    twelve_weeks_ago = (datetime.now() - timedelta(weeks=12)).strftime("%Y-%m-%d")
    freq_data = db.execute("""
        SELECT strftime('%Y-W%W', workout_date) as week, COUNT(*) as count
        FROM workouts WHERE user_id = ? AND workout_date >= ? GROUP BY week ORDER BY week
    """, (uid, twelve_weeks_ago)).fetchall()
    selected_exercise = request.args.get("exercise_id", "")
    progression_data = []
    if selected_exercise:
        progression_data = db.execute("""
            SELECT w.workout_date, MAX(ws.weight) as max_weight, MAX(ws.reps) as max_reps
            FROM workout_sets ws JOIN workouts w ON w.id = ws.workout_id
            WHERE w.user_id = ? AND ws.exercise_id = ?
            GROUP BY w.workout_date ORDER BY w.workout_date
        """, (uid, selected_exercise)).fetchall()
    return render_template("stats.html",
        exercises_done=[dict(r) for r in exercises_done],
        weekly_volume=[dict(r) for r in weekly_volume],
        muscle_dist=[dict(r) for r in muscle_dist],
        freq_data=[dict(r) for r in freq_data],
        progression_data=[dict(r) for r in progression_data],
        selected_exercise=selected_exercise)


# ─────────────────────────────────────────────
#  BMI CALCULATOR
# ─────────────────────────────────────────────
@app.route("/bmi", methods=["GET", "POST"])
@login_required
def bmi():
    result = None
    if request.method == "POST":
        try:
            height_cm = float(request.form.get("height_cm", 0))
            weight_kg = float(request.form.get("weight_kg", 0))
            age       = int(request.form.get("age", 0))
            gender    = request.form.get("gender", "male")
            if height_cm > 0 and weight_kg > 0:
                h_m = height_cm / 100
                bmi_val = weight_kg / (h_m ** 2)
                if bmi_val < 18.5:
                    category, color = "Underweight", "info"
                elif bmi_val < 25:
                    category, color = "Normal weight", "success"
                elif bmi_val < 30:
                    category, color = "Overweight", "warning"
                else:
                    category, color = "Obese", "danger"
                # BMR (Mifflin-St Jeor)
                if gender == "male":
                    bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
                else:
                    bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age - 161
                result = {
                    "bmi": round(bmi_val, 1),
                    "category": category,
                    "color": color,
                    "bmr": round(bmr),
                    "tdee_sedentary":   round(bmr * 1.2),
                    "tdee_light":       round(bmr * 1.375),
                    "tdee_moderate":    round(bmr * 1.55),
                    "tdee_active":      round(bmr * 1.725),
                    "ideal_weight_low":  round(18.5 * h_m ** 2, 1),
                    "ideal_weight_high": round(24.9 * h_m ** 2, 1),
                }
        except (ValueError, ZeroDivisionError):
            flash("Please enter valid numbers.", "danger")
    return render_template("bmi.html", result=result)


# ─────────────────────────────────────────────
#  BODY WEIGHT TRACKER
# ─────────────────────────────────────────────
@app.route("/bodyweight", methods=["GET", "POST"])
@login_required
def bodyweight():
    db = get_db()
    uid = session["user_id"]
    if request.method == "POST":
        weight_kg   = request.form.get("weight_kg")
        logged_date = request.form.get("logged_date")
        notes       = request.form.get("notes", "").strip()
        if weight_kg and logged_date:
            # Upsert: replace if same date
            db.execute("""
                INSERT INTO body_weight (user_id, weight_kg, logged_date, notes)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, logged_date) DO UPDATE SET weight_kg=excluded.weight_kg, notes=excluded.notes
            """, (uid, weight_kg, logged_date, notes))
            db.commit()
            flash("Weight logged! 📊", "success")
        return redirect("/bodyweight")
    logs = db.execute(
        "SELECT * FROM body_weight WHERE user_id = ? ORDER BY logged_date DESC LIMIT 60",
        (uid,)
    ).fetchall()
    chart_data = db.execute(
        "SELECT logged_date, weight_kg FROM body_weight WHERE user_id = ? ORDER BY logged_date ASC LIMIT 60",
        (uid,)
    ).fetchall()
    return render_template("bodyweight.html", logs=logs,
                           chart_data=[dict(r) for r in chart_data],
                           today=datetime.now().strftime("%Y-%m-%d"))


# ─────────────────────────────────────────────
#  NUTRITION LOGGER
# ─────────────────────────────────────────────
@app.route("/nutrition", methods=["GET", "POST"])
@login_required
def nutrition():
    db = get_db()
    uid = session["user_id"]
    selected_date = request.args.get("date", datetime.now().strftime("%Y-%m-%d"))

    if request.method == "POST":
        food_name  = request.form.get("food_name", "").strip()
        calories   = request.form.get("calories", 0)
        protein_g  = request.form.get("protein_g", 0)
        carbs_g    = request.form.get("carbs_g", 0)
        fat_g      = request.form.get("fat_g", 0)
        meal_type  = request.form.get("meal_type", "Snack")
        log_date   = request.form.get("log_date", selected_date)
        if food_name:
            db.execute("""
                INSERT INTO nutrition_log (user_id, food_name, calories, protein_g, carbs_g, fat_g, meal_type, log_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (uid, food_name, calories, protein_g, carbs_g, fat_g, meal_type, log_date))
            db.commit()
            flash(f"'{food_name}' added! 🥗", "success")
        return redirect(f"/nutrition?date={log_date}")

    logs = db.execute(
        "SELECT * FROM nutrition_log WHERE user_id = ? AND log_date = ? ORDER BY meal_type, id",
        (uid, selected_date)
    ).fetchall()
    totals = db.execute("""
        SELECT SUM(calories) as cal, SUM(protein_g) as prot,
               SUM(carbs_g) as carbs, SUM(fat_g) as fat
        FROM nutrition_log WHERE user_id = ? AND log_date = ?
    """, (uid, selected_date)).fetchone()
    weekly = db.execute("""
        SELECT log_date, SUM(calories) as total_cal
        FROM nutrition_log WHERE user_id = ?
        AND log_date >= date('now', '-7 days')
        GROUP BY log_date ORDER BY log_date
    """, (uid,)).fetchall()
    return render_template("nutrition.html", logs=logs, totals=totals,
                           selected_date=selected_date,
                           weekly=[dict(r) for r in weekly])


@app.route("/delete_nutrition/<int:entry_id>", methods=["POST"])
@login_required
def delete_nutrition(entry_id):
    db = get_db()
    date_row = db.execute("SELECT log_date FROM nutrition_log WHERE id = ? AND user_id = ?",
                          (entry_id, session["user_id"])).fetchone()
    db.execute("DELETE FROM nutrition_log WHERE id = ? AND user_id = ?", (entry_id, session["user_id"]))
    db.commit()
    redirect_date = date_row["log_date"] if date_row else datetime.now().strftime("%Y-%m-%d")
    return redirect(f"/nutrition?date={redirect_date}")


# ─────────────────────────────────────────────
#  WEEKLY WORKOUT PLAN
# ─────────────────────────────────────────────
@app.route("/plan", methods=["GET", "POST"])
@login_required
def plan():
    db = get_db()
    uid = session["user_id"]
    if request.method == "POST":
        action = request.form.get("action")
        if action == "add":
            day       = request.form.get("day_of_week")
            ex_id     = request.form.get("exercise_id")
            sets      = request.form.get("planned_sets", 3)
            reps      = request.form.get("planned_reps", "8-12")
            notes     = request.form.get("notes", "").strip()
            if day and ex_id:
                db.execute("""
                    INSERT INTO weekly_plan (user_id, day_of_week, exercise_id, planned_sets, planned_reps, notes)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (uid, day, ex_id, sets, reps, notes))
                db.commit()
                flash("Exercise added to plan! 📅", "success")
        elif action == "delete":
            plan_id = request.form.get("plan_id")
            db.execute("DELETE FROM weekly_plan WHERE id = ? AND user_id = ?", (plan_id, uid))
            db.commit()
            flash("Removed from plan.", "info")
        return redirect("/plan")

    exercises = db.execute("SELECT * FROM exercises ORDER BY muscle_group, name").fetchall()
    plan_rows = db.execute("""
        SELECT wp.*, e.name as exercise_name, e.muscle_group
        FROM weekly_plan wp JOIN exercises e ON e.id = wp.exercise_id
        WHERE wp.user_id = ? ORDER BY wp.day_of_week, e.name
    """, (uid,)).fetchall()
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    plan_by_day = {day: [] for day in days}
    for row in plan_rows:
        plan_by_day[row["day_of_week"]].append(row)
    return render_template("plan.html", plan_by_day=plan_by_day, days=days, exercises=exercises)


# ─────────────────────────────────────────────
#  PROGRESS PHOTOS
# ─────────────────────────────────────────────
@app.route("/photos", methods=["GET", "POST"])
@login_required
def photos():
    db = get_db()
    uid = session["user_id"]
    if request.method == "POST":
        file  = request.files.get("photo")
        notes = request.form.get("notes", "").strip()
        photo_date = request.form.get("photo_date", datetime.now().strftime("%Y-%m-%d"))
        if file and allowed_file(file.filename):
            filename = secure_filename(f"user{uid}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{file.filename}")
            os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            db.execute(
                "INSERT INTO progress_photos (user_id, filename, notes, photo_date) VALUES (?, ?, ?, ?)",
                (uid, filename, notes, photo_date)
            )
            db.commit()
            flash("Progress photo uploaded! 📸", "success")
        else:
            flash("Please upload a valid image (JPG, PNG, GIF, WEBP).", "danger")
        return redirect("/photos")
    all_photos = db.execute(
        "SELECT * FROM progress_photos WHERE user_id = ? ORDER BY photo_date DESC",
        (uid,)
    ).fetchall()
    return render_template("photos.html", photos=all_photos,
                           today=datetime.now().strftime("%Y-%m-%d"))


@app.route("/delete_photo/<int:photo_id>", methods=["POST"])
@login_required
def delete_photo(photo_id):
    db = get_db()
    uid = session["user_id"]
    row = db.execute("SELECT filename FROM progress_photos WHERE id = ? AND user_id = ?", (photo_id, uid)).fetchone()
    if row:
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], row["filename"])
        if os.path.exists(filepath):
            os.remove(filepath)
        db.execute("DELETE FROM progress_photos WHERE id = ?", (photo_id,))
        db.commit()
        flash("Photo deleted.", "info")
    return redirect("/photos")


# ─────────────────────────────────────────────
#  EMAIL REMINDERS (settings only — no SMTP needed)
# ─────────────────────────────────────────────
@app.route("/reminders", methods=["GET", "POST"])
@login_required
def reminders():
    db = get_db()
    uid = session["user_id"]
    if request.method == "POST":
        action = request.form.get("action")
        if action == "save":
            email      = request.form.get("email", "").strip()
            rest_after = int(request.form.get("rest_after_days", 3))
            enabled    = 1 if request.form.get("enabled") else 0
            db.execute("""
                INSERT INTO reminder_settings (user_id, email, rest_after_days, enabled)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    email=excluded.email,
                    rest_after_days=excluded.rest_after_days,
                    enabled=excluded.enabled
            """, (uid, email, rest_after, enabled))
            db.commit()
            flash("Reminder settings saved! ✅", "success")
        return redirect("/reminders")

    settings = db.execute("SELECT * FROM reminder_settings WHERE user_id = ?", (uid,)).fetchone()
    # Check if a reminder would be sent today
    last_workout = db.execute(
        "SELECT MAX(workout_date) as last FROM workouts WHERE user_id = ?", (uid,)
    ).fetchone()
    days_since = None
    reminder_due = False
    if last_workout and last_workout["last"]:
        last_date = datetime.strptime(last_workout["last"], "%Y-%m-%d").date()
        days_since = (datetime.now().date() - last_date).days
        if settings and settings["enabled"] and days_since >= settings["rest_after_days"]:
            reminder_due = True

    return render_template("reminders.html", settings=settings,
                           days_since=days_since, reminder_due=reminder_due)


# ─────────────────────────────────────────────
#  PROFILE
# ─────────────────────────────────────────────
@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    db = get_db()
    uid = session["user_id"]
    if request.method == "POST":
        action = request.form.get("action")
        if action == "change_password":
            current = request.form.get("current_password")
            new_pw  = request.form.get("new_password")
            confirm = request.form.get("confirm_password")
            user = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
            if not check_password_hash(user["hash"], current):
                flash("Current password is incorrect.", "danger")
            elif new_pw != confirm:
                flash("New passwords don't match.", "danger")
            elif len(new_pw) < 6:
                flash("Password must be at least 6 characters.", "danger")
            else:
                db.execute("UPDATE users SET hash = ? WHERE id = ?", (generate_password_hash(new_pw), uid))
                db.commit()
                flash("Password updated!", "success")
        elif action == "add_goal":
            goal_type = request.form.get("goal_type")
            target    = request.form.get("target_value")
            if goal_type and target:
                db.execute("INSERT INTO goals (user_id, goal_type, target_value, current_value) VALUES (?, ?, ?, 0)",
                           (uid, goal_type, target))
                db.commit()
                flash("Goal added!", "success")
    user  = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    goals = db.execute("SELECT * FROM goals WHERE user_id = ?", (uid,)).fetchall()
    stats = get_user_stats(db, uid)
    return render_template("profile.html", user=user, goals=goals, stats=stats)


@app.route("/delete_goal/<int:goal_id>", methods=["POST"])
@login_required
def delete_goal(goal_id):
    db = get_db()
    db.execute("DELETE FROM goals WHERE id = ? AND user_id = ?", (goal_id, session["user_id"]))
    db.commit()
    return jsonify({"status": "ok"})


# ─────────────────────────────────────────────
#  API: exercise progression
# ─────────────────────────────────────────────
@app.route("/api/progression/<int:exercise_id>")
@login_required
def api_progression(exercise_id):
    db = get_db()
    rows = db.execute("""
        SELECT w.workout_date, MAX(ws.weight) as max_weight
        FROM workout_sets ws JOIN workouts w ON w.id = ws.workout_id
        WHERE w.user_id = ? AND ws.exercise_id = ?
        GROUP BY w.workout_date ORDER BY w.workout_date
    """, (session["user_id"], exercise_id)).fetchall()
    return jsonify([{"date": r["workout_date"], "weight": r["max_weight"]} for r in rows])


if __name__ == "__main__":
    app.run(debug=True)
