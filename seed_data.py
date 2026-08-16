# seed_data.py - Insert realistic sample data if tables are empty
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from werkzeug.security import generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
conn = sqlite3.connect(str(BASE_DIR / "data.db"))
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# ---- Migrate older data.db schema to match app.py ----
def add_column(table, column, ddl):
    cols = [r[1] for r in cur.execute(f"PRAGMA table_info({table})")]
    if column not in cols:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
        print(f"Migrated: added {table}.{column}")

add_column("orphanages", "members", "INTEGER")
add_column("orphanages", "hours", "TEXT")
add_column("orphanages", "veg", "INTEGER")
add_column("orphanages", "nonveg", "INTEGER")
add_column("slum_areas", "people", "INTEGER")
add_column("slum_areas", "ngo", "TEXT")
add_column("messages", "created_at", "TEXT")
conn.commit()

def now_iso(days_ago=0):
    return (datetime.utcnow() - timedelta(days=days_ago)).isoformat()

# ---- Sample users ----
if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
    cur.executemany(
        "INSERT INTO users (name, email, password, role, created_at) VALUES (?, ?, ?, ?, ?)",
        [
            ("Priya Sharma", "priya@example.com", generate_password_hash("priya1234"), "user", now_iso(20)),
            ("Rahul Verma", "rahul@example.com", generate_password_hash("rahul1234"), "user", now_iso(14)),
            ("Anjali Iyer", "anjali@example.com", generate_password_hash("anjali1234"), "user", now_iso(6)),
        ],
    )
    print("Seeded 3 sample users")

# ---- Sample orphanages ----
orphanages = [
    ("Shanti Niketan Children's Home", "12, Gandhi Street, T. Nagar, Chennai, Tamil Nadu 600017", "+91 98400 12345", 85, "8 AM - 8 PM", 60, 25),
    ("Little Angels Orphanage", "45, 100 Feet Road, Indiranagar, Bengaluru, Karnataka 560038", "+91 98860 23456", 120, "7 AM - 9 PM", 95, 25),
    ("Bal Ashram Trust", "78, Linking Road, Bandra West, Mumbai, Maharashtra 400050", "+91 98200 34567", 200, "Open 24x7", 140, 60),
    ("Annai Sneha Illam", "3, Avinashi Road, Peelamedu, Coimbatore, Tamil Nadu 641004", "+91 94430 45678", 65, "8 AM - 6 PM", 65, 0),
    ("Hope & Care Orphanage", "22, Road No. 5, Banjara Hills, Hyderabad, Telangana 500034", "+91 98490 56789", 150, "7 AM - 9 PM", 100, 50),
    ("Nirmala Bal Bhavan", "110, Main Market, Kalkaji, New Delhi 110019", "+91 98110 67890", 95, "8 AM - 8 PM", 70, 25),
]
if cur.execute("SELECT COUNT(*) FROM orphanages").fetchone()[0] == 0:
    cur.executemany(
        "INSERT INTO orphanages (name, address, contact, members, hours, veg, nonveg) VALUES (?, ?, ?, ?, ?, ?, ?)",
        orphanages,
    )
    print(f"Seeded {len(orphanages)} orphanages")

# ---- Sample slum areas ----
slums = [
    ("Dharavi Community Zone", "Dharavi, Sion Bandra Link Road, Mumbai, Maharashtra 400017", 950, "Mumbai Food Bank", "+91 98202 11111"),
    ("Kannagi Nagar", "Okkiyam Thoraipakkam, Chennai, Tamil Nadu 600096", 800, "Chennai Cares Foundation", "+91 98410 22222"),
    ("Cheeta Camp", "Antop Hill, Mumbai, Maharashtra 400037", 700, "Akshaya Patra Volunteers", "+91 98203 33333"),
    ("Rajiv Gandhi Nagar", "Byatarayanapura, Bengaluru, Karnataka 560092", 500, "Bengaluru Hope Trust", "+91 98864 44444"),
    ("Peth Area Slums", "Kasba Peth, Pune, Maharashtra 411011", 350, "Pune Annapurna Seva", "+91 98225 55555"),
    ("Govindpuri Colony", "Govindpuri, Kalkaji, New Delhi 110019", 450, "Delhi Daan NGO", "+91 98117 66666"),
    ("Vadapalani Slum Belt", "Vadapalani, Chennai, Tamil Nadu 600026", 300, "Tamil Nadu Food Relief", "+91 98400 77777"),
]
if cur.execute("SELECT COUNT(*) FROM slum_areas").fetchone()[0] == 0:
    cur.executemany(
        "INSERT INTO slum_areas (name, address, people, ngo, contact) VALUES (?, ?, ?, ?, ?)",
        slums,
    )
    print(f"Seeded {len(slums)} slum areas")

# ---- Sample food posts ----
food_posts = [
    (2, "Chicken Biryani for 50", "Leftover biryani from a wedding reception, packed and sealed. Still fresh, great for a community lunch.", "Velachery, Chennai", "Non-Vegetarian", 50, "Today 5:00 PM - 7:00 PM", 2),
    (1, "Fresh Sandwiches & Fruits", "Catering surplus from an office event: veg sandwiches and assorted fruits.", "T. Nagar, Chennai", "Vegetarian", 40, "Today 4:00 PM - 6:00 PM", 1),
    (3, "Temple Prasadam - Rice & Sambar", "Daily prasadam from a local temple, enough for a big crowd. Veg only.", "Mylapore, Chennai", "Vegetarian", 100, "Tomorrow 11:00 AM - 1:00 PM", 0),
    (2, "Veg Biryani Catering Leftover", "Freshly cooked veg biryani with raita from a cancelled catering order.", "Nungambakkam, Chennai", "Vegetarian", 30, "Today 6:00 PM - 8:00 PM", 3),
    (1, "Kheer & Sweets from Festival", "Festival leftover kheer, jalebi and ladoo. Veg, suitable for children.", "Purasaiwalkam, Chennai", "Vegetarian", 25, "Tomorrow 9:00 AM - 11:00 AM", 1),
    (3, "Idli-Dosa Batter & Chutney", "Home-made surplus from a family get-together. Ready-to-cook breakfast items.", "Anna Nagar, Chennai", "Vegetarian", 20, "Today 7:00 AM - 9:00 AM", 4),
]
if cur.execute("SELECT COUNT(*) FROM food_posts").fetchone()[0] == 0:
    for uid, title, desc, loc, ftype, servings, pickup, days_ago in food_posts:
        cur.execute(
            """INSERT INTO food_posts (user_id, title, description, image_path, location, food_type, servings, pickup_time, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (uid, title, desc, None, loc, ftype, servings, pickup, now_iso(days_ago)),
        )
    print(f"Seeded {len(food_posts)} food posts")

# ---- Sample messages ----
if cur.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0:
    cur.executemany(
        "INSERT INTO messages (name, email, message, created_at) VALUES (?, ?, ?, ?)",
        [
            ("Suresh Kumar", "+91 98765 43210", "Donate to: Kannagi Nagar slum, Location: Chennai, Occasion: Community lunch. Msg: Can donate biryani for 80 people on Sunday.", now_iso(4)),
            ("Meena Lakshmi", "+91 90000 12345", "Donate to: Little Angels Orphanage, Location: Bengaluru, Occasion: Birthday party. Msg: Bringing cakes and snacks on Saturday.", now_iso(2)),
        ],
    )
    print("Seeded 2 messages")

conn.commit()
conn.close()
print("Seed complete.")
