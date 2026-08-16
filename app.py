# app.py
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, send_from_directory, abort
)
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

# -------------------------
# Configuration
# -------------------------
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data.db"
UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-very-secret-key-change-this")
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB limit

# -------------------------
# Database helpers
# -------------------------
def get_db_connection():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cur = conn.cursor()

    # Users: role can be 'admin' or 'user'
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'user',
        created_at TEXT
    )""")

    # Food posts created by users
    cur.execute("""
    CREATE TABLE IF NOT EXISTS food_posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        title TEXT,
        description TEXT,
        image_path TEXT,
        location TEXT,
        food_type TEXT,
        servings INTEGER,
        pickup_time TEXT,
        created_at TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )""")

    # Orphanages and slum areas (admin-managed)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS orphanages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        address TEXT,
        contact TEXT,
        members INTEGER,
        hours TEXT,
        veg INTEGER,
        nonveg INTEGER
    )""")

    cur.execute("""
    CREATE TABLE IF NOT EXISTS slum_areas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        address TEXT,
        people INTEGER,
        ngo TEXT,
        contact TEXT
    )""")

    # Messages / contact form
    cur.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT,
        message TEXT,
        created_at TEXT
    )""")

    conn.commit()

    # Create a default admin account if none exists (for dev). Change password after first login.
    cur.execute("SELECT * FROM users WHERE role='admin' LIMIT 1")
    admin_exists = cur.fetchone()
    if not admin_exists:
        pw = generate_password_hash("adminpass123")
        cur.execute("INSERT INTO users (name,email,password,role,created_at) VALUES (?,?,?,?,?)",
                    ("Admin", "admin@example.com", pw, "admin", datetime.utcnow().isoformat()))
        conn.commit()
        print("Default admin created: admin@example.com / adminpass123  (change immediately)")

    conn.close()

# Initialize DB at startup
init_db()

# -------------------------
# Utility functions
# -------------------------
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    conn = get_db_connection()
    user = conn.execute("SELECT id, name, email, role FROM users WHERE id = ?", (uid,)).fetchone()
    conn.close()
    return user

def login_required(f):
    # simple decorator replacement for brevity (not a real decorator)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access that page.", "warning")
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

# -------------------------
# Routes - Public
# -------------------------
@app.route("/")
def index():
    # show top stats and latest posts
    conn = get_db_connection()
    stats = {
        "orphans": conn.execute("SELECT COUNT(*) FROM orphanages").fetchone()[0] or 0,
        "slums": conn.execute("SELECT COUNT(*) FROM slum_areas").fetchone()[0] or 0,
        "meals": conn.execute("SELECT SUM(servings) FROM food_posts").fetchone()[0] or 0
    }
    posts = conn.execute("SELECT p.*, u.name as user_name FROM food_posts p LEFT JOIN users u ON u.id=p.user_id ORDER BY p.created_at DESC LIMIT 6").fetchall()
    conn.close()
    return render_template("index.html", stats=stats, posts=posts, user=current_user())

@app.route("/orphanages")
def orphanages():
    conn = get_db_connection()
    homes = conn.execute("SELECT * FROM orphanages ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("orphanages.html", homes=homes, user=current_user())

@app.route("/slum-areas")
def slum_areas():
    conn = get_db_connection()
    areas = conn.execute("SELECT * FROM slum_areas ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("slum_areas.html", areas=areas, user=current_user())

@app.route("/map")
def show_map():
    # Map page (Leaflet) shows markers for orphanages and slum areas
    conn = get_db_connection()
    orphanages = conn.execute("SELECT * FROM orphanages").fetchall()
    slums = conn.execute("SELECT * FROM slum_areas").fetchall()
    conn.close()
    return render_template("map.html", orphanages=orphanages, slums=slums, user=current_user())

# -------------------------
# Share / Donate
# -------------------------
@app.route("/share-food", methods=["GET", "POST"])
def share_food():
    if request.method == "POST":
        title = request.form.get("title") or request.form.get("event_name") or "Shared Food"
        description = request.form.get("description") or request.form.get("notes") or ""
        location = request.form.get("location")
        food_type = request.form.get("food_type", "Vegetarian")
        servings = request.form.get("servings") or request.form.get("approximate_servings") or 0
        pickup_time = request.form.get("pickup_time") or request.form.get("pickup_time")
        image = request.files.get("image")

        image_path = None
        if image and image.filename != "" and allowed_file(image.filename):
            filename = f"{int(datetime.utcnow().timestamp())}_{secure_filename(image.filename)}"
            save_path = Path(app.config["UPLOAD_FOLDER"]) / filename
            image.save(save_path)
            image_path = f"uploads/{filename}"

        conn = get_db_connection()
        conn.execute(
            """INSERT INTO food_posts (user_id, title, description, image_path, location, food_type, servings, pickup_time, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (session.get("user_id"), title, description, image_path, location, food_type, servings, pickup_time, datetime.utcnow().isoformat())
        )
        conn.commit()
        conn.close()
        flash("Food shared successfully — volunteers will contact you if needed.", "success")
        return redirect(url_for("share_food"))
    return render_template("share_food.html", user=current_user())

@app.route("/donate-food", methods=["GET", "POST"])
def donate_food():
    if request.method == "POST":
        name = request.form.get("name")
        contact = request.form.get("contact")
        occasion = request.form.get("occasion")
        donate_to = request.form.get("donate_to")
        location = request.form.get("location")
        message = request.form.get("message")

        conn = get_db_connection()
        conn.execute("INSERT INTO messages (name, email, message, created_at) VALUES (?, ?, ?, ?)",
                     (name, contact, f"Donate to: {donate_to}, Location: {location}, Occasion: {occasion}. Msg: {message}", datetime.utcnow().isoformat()))
        conn.commit()
        conn.close()
        flash("Donation request submitted. Thank you!", "success")
        return redirect(url_for("donate_food"))
    return render_template("donate_food.html", user=current_user())

# -------------------------
# Authentication
# -------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")
        role = request.form.get("role") or "user"

        if not name or not email or not password:
            flash("Please fill all required fields.", "warning")
            return redirect(url_for("register"))

        pw_hash = generate_password_hash(password)
        conn = get_db_connection()
        try:
            conn.execute("INSERT INTO users (name,email,password,role,created_at) VALUES (?, ?, ?, ?, ?)",
                         (name, email, pw_hash, role, datetime.utcnow().isoformat()))
            conn.commit()
            flash("Registration successful — please log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("That email is already registered.", "danger")
            return redirect(url_for("register"))
        finally:
            conn.close()
    return render_template("register.html", user=current_user())

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["username"] = user["name"]
            session["role"] = user["role"]
            flash(f"Welcome back, {user['name']}!", "success")
            next_page = request.args.get("next") or url_for("dashboard")
            return redirect(next_page)
        else:
            flash("Invalid email or password.", "danger")
            return redirect(url_for("login"))
    return render_template("login.html", user=current_user())

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("index"))

# -------------------------
# Dashboard & Admin
# -------------------------
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        flash("Please log in to view the dashboard.", "warning")
        return redirect(url_for("login", next=url_for("dashboard")))
    conn = get_db_connection()
    user = conn.execute("SELECT id, name, email, role FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    if not user:
        conn.close()
        session.clear()
        flash("User not found. Please log in again.", "warning")
        return redirect(url_for("login"))

    # Admin sees all posts and management features
    if user["role"] == "admin":
        posts = conn.execute("SELECT p.*, u.name as user_name FROM food_posts p LEFT JOIN users u ON u.id=p.user_id ORDER BY p.created_at DESC").fetchall()
        orphanages = conn.execute("SELECT * FROM orphanages ORDER BY id DESC").fetchall()
        slums = conn.execute("SELECT * FROM slum_areas ORDER BY id DESC").fetchall()
        messages = conn.execute("SELECT * FROM messages ORDER BY id DESC").fetchall()
        conn.close()
        return render_template("admin_dashboard.html", user=user, posts=posts, orphanages=orphanages, slums=slums, messages=messages)
    else:
        # Regular user sees their posts
        posts = conn.execute("SELECT * FROM food_posts WHERE user_id = ? ORDER BY created_at DESC", (user["id"],)).fetchall()
        conn.close()
        return render_template("dashboard.html", user=user, posts=posts)

# Admin: add orphanage
@app.route("/admin/add-orphanage", methods=["POST"])
def add_orphanage():
    if session.get("role") != "admin":
        abort(403)
    form = request.form
    conn = get_db_connection()
    conn.execute(
        "INSERT INTO orphanages (name,address,contact,members,hours,veg,nonveg) VALUES (?,?,?,?,?,?,?)",
        (form.get("name"), form.get("address"), form.get("contact"), form.get("members") or 0, form.get("hours"), form.get("veg") or 0, form.get("nonveg") or 0)
    )
    conn.commit()
    conn.close()
    flash("Orphanage added.", "success")
    return redirect(url_for("dashboard"))

# Admin: add slum
@app.route("/admin/add-slum", methods=["POST"])
def add_slum():
    if session.get("role") != "admin":
        abort(403)
    form = request.form
    conn = get_db_connection()
    conn.execute(
        "INSERT INTO slum_areas (name,address,people,ngo,contact) VALUES (?,?,?,?,?)",
        (form.get("name"), form.get("address"), form.get("people") or 0, form.get("ngo"), form.get("contact"))
    )
    conn.commit()
    conn.close()
    flash("Slum area added.", "success")
    return redirect(url_for("dashboard"))

# Delete food post (owner or admin)
@app.route("/post/delete/<int:post_id>", methods=["POST"])
def delete_post(post_id):
    if "user_id" not in session:
        abort(403)
    conn = get_db_connection()
    post = conn.execute("SELECT * FROM food_posts WHERE id = ?", (post_id,)).fetchone()
    if not post:
        conn.close()
        flash("Post not found.", "warning")
        return redirect(url_for("dashboard"))

    if session.get("role") != "admin" and post["user_id"] != session.get("user_id"):
        conn.close()
        abort(403)

    # remove image file if exists
    if post["image_path"]:
        img_path = BASE_DIR / "static" / post["image_path"]
        try:
            if img_path.exists():
                img_path.unlink()
        except Exception:
            pass

    conn.execute("DELETE FROM food_posts WHERE id = ?", (post_id,))
    conn.commit()
    conn.close()
    flash("Post deleted.", "info")
    return redirect(url_for("dashboard"))

# -------------------------
# Static file serving for uploaded images (optional)
# -------------------------
@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

# -------------------------
# Error handlers (simple)
# -------------------------
@app.errorhandler(403)
def forbidden(e):
    return render_template("403.html", user=current_user()), 403

@app.errorhandler(404)
def not_found(e):
    return render_template("404.html", user=current_user()), 404

# -------------------------
# Run the app
# -------------------------
if __name__ == "__main__":
    # init_db()  # comment this out after DB is created once
    app.run(debug=True)

