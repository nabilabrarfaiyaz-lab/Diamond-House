from flask import Flask, request, redirect, url_for, session, flash
import sqlite3
import os
import secrets
import uuid
from datetime import datetime
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from markupsafe import escape

# =====================================================
# DIAMOND HOUSE - COMPLETE FLASK WEBSITE
# =====================================================

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "diamond-house-change-this-secret-key"
)

DB_NAME = "diamond_house.db"

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")

# =====================================================
# DATABASE
# =====================================================

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def column_exists(conn, table, column):
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return any(row["name"] == column for row in rows)


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT,
            password TEXT NOT NULL,
            created TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_code TEXT UNIQUE,
            user_id INTEGER,
            game TEXT,
            package TEXT,
            price REAL,
            player_uid TEXT,
            payment_method TEXT,
            transaction_id TEXT,
            status TEXT DEFAULT 'Pending',
            created TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            message TEXT,
            created TEXT,
            seen INTEGER DEFAULT 0
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            name TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS packages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game TEXT,
            package_name TEXT,
            price REAL,
            active INTEGER DEFAULT 1
        )
    """)

    # পুরোনো ডাটাবেজে sender_number না থাকলে যোগ করবে
    if not column_exists(conn, "orders", "sender_number"):
        cur.execute("ALTER TABLE orders ADD COLUMN sender_number TEXT")

    # Default games and packages
    game_packages = [
        ("PUBG Mobile", "60 UC", 120),
        ("PUBG Mobile", "325 UC", 600),
        ("PUBG Mobile", "660 UC", 1150),
        ("PUBG Mobile", "1800 UC", 2900),

        ("Free Fire", "100 Diamonds", 85),
        ("Free Fire", "210 Diamonds", 165),
        ("Free Fire", "530 Diamonds", 410),
        ("Free Fire", "1080 Diamonds", 820),

        ("FC Mobile", "100 FC Points", 100),
        ("FC Mobile", "500 FC Points", 450),
        ("FC Mobile", "1000 FC Points", 850),

        ("eFootball", "100 Coins", 100),
        ("eFootball", "550 Coins", 450),
        ("eFootball", "1200 Coins", 900),

        ("Minecraft", "Minecraft Account", 250),
        ("Minecraft", "Minecraft Gift", 350),

        ("Mobile Legends", "86 Diamonds", 150),
        ("Mobile Legends", "172 Diamonds", 290),
        ("Mobile Legends", "257 Diamonds", 420)
    ]

    for game, package, price in game_packages:
        exists = cur.execute(
            "SELECT id FROM packages WHERE game=? AND package_name=?",
            (game, package)
        ).fetchone()

        if not exists:
            cur.execute("""
                INSERT INTO packages (game, package_name, price, active)
                VALUES (?, ?, ?, 1)
            """, (game, package, price))

    default_settings = {
        "site_name": "Diamond House",
        "site_description": "Your Trusted Gaming Top-Up Store",
        "bkash": "01873245042",
        "nagad": "YOUR_NAGAD_NUMBER",
        "rocket": "YOUR_ROCKET_NUMBER",
        "whatsapp": "",
        "facebook": "",
        "contact": "",
        "notice": "Welcome to Diamond House!"
    }

    for name, value in default_settings.items():
        cur.execute("""
            INSERT OR IGNORE INTO settings (name, value)
            VALUES (?, ?)
        """, (name, value))

    conn.commit()
    conn.close()


def get_setting(name, default=""):
    conn = get_db()
    row = conn.execute(
        "SELECT value FROM settings WHERE name=?",
        (name,)
    ).fetchone()
    conn.close()

    return row["value"] if row else default


def save_setting(name, value):
    conn = get_db()
    conn.execute("""
        INSERT INTO settings (name, value)
        VALUES (?, ?)
        ON CONFLICT(name) DO UPDATE SET value=excluded.value
    """, (name, value))
    conn.commit()
    conn.close()


init_db()

# =====================================================
# DESIGN
# =====================================================

CSS = """
* {
    box-sizing: border-box;
}

body {
    margin: 0;
    background: #080d19;
    color: #ffffff;
    font-family: Arial, sans-serif;
}

a {
    color: inherit;
    text-decoration: none;
}

header {
    background: #101a30;
    border-bottom: 1px solid #24395f;
    padding: 17px 5%;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
}

.logo {
    font-size: 24px;
    font-weight: bold;
    color: #39a9ff;
}

nav {
    display: flex;
    gap: 15px;
    flex-wrap: wrap;
}

nav a {
    color: #d9e8ff;
    font-size: 14px;
}

nav a:hover {
    color: #39a9ff;
}

.container {
    width: 92%;
    max-width: 1100px;
    margin: 25px auto;
}

.hero {
    background: linear-gradient(135deg, #10294d, #10203b, #09101f);
    border: 1px solid #24528a;
    padding: 38px 22px;
    border-radius: 18px;
    text-align: center;
    margin-bottom: 25px;
}

.hero h1 {
    color: #55b5ff;
    font-size: 34px;
    margin: 5px 0 12px;
}

.hero p {
    color: #c6d8ef;
}

.notice {
    background: #142b48;
    border-left: 4px solid #39a9ff;
    padding: 13px;
    border-radius: 8px;
    margin: 15px 0;
}

.grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
    gap: 15px;
}

.game-card {
    background: #111d32;
    border: 1px solid #263f65;
    padding: 20px 12px;
    border-radius: 14px;
    text-align: center;
    transition: 0.2s;
}

.game-card:hover {
    border-color: #39a9ff;
    transform: translateY(-3px);
}

.game-icon {
    width: 72px;
    height: 72px;
    margin: auto;
    border-radius: 18px;
    display: flex;
    justify-content: center;
    align-items: center;
    font-size: 36px;
    background: linear-gradient(135deg, #174d83, #10223f);
}

.game-card h3 {
    font-size: 16px;
    margin-bottom: 0;
}

.card {
    background: #111d32;
    border: 1px solid #263f65;
    padding: 20px;
    border-radius: 14px;
    margin-bottom: 18px;
}

input, select, textarea {
    width: 100%;
    padding: 13px;
    background: #091426;
    border: 1px solid #304b70;
    border-radius: 8px;
    color: white;
    margin: 7px 0 15px;
    outline: none;
}

input:focus, select:focus, textarea:focus {
    border-color: #39a9ff;
}

button, .btn {
    display: inline-block;
    background: #1689e8;
    color: white;
    border: none;
    padding: 12px 18px;
    border-radius: 8px;
    cursor: pointer;
    font-weight: bold;
    margin: 4px 2px;
}

button:hover, .btn:hover {
    background: #0870c5;
}

.btn-secondary {
    background: #263c5d;
}

.btn-danger {
    background: #bd3434;
}

table {
    width: 100%;
    border-collapse: collapse;
    min-width: 650px;
}

th, td {
    border-bottom: 1px solid #2a3e5d;
    padding: 11px;
    text-align: left;
    font-size: 13px;
}

th {
    color: #5db7ff;
}

.table-wrap {
    overflow-x: auto;
}

.status {
    color: #ffd166;
    font-weight: bold;
}

.success {
    color: #57e39a;
}

.error {
    color: #ff7777;
}

footer {
    text-align: center;
    padding: 25px;
    margin-top: 50px;
    background: #101a30;
    color: #9db2cf;
    font-size: 13px;
}

.small {
    color: #9db2cf;
    font-size: 13px;
}

.price {
    color: #58b8ff;
    font-weight: bold;
    font-size: 18px;
}

hr {
    border: 0;
    border-top: 1px solid #263f65;
    margin: 20px 0;
}

@media(max-width: 600px) {
    header {
        padding: 15px;
    }

    .hero h1 {
        font-size: 26px;
    }

    nav {
        gap: 10px;
    }
}
"""


def page(title, body):
    username = escape(session.get("username", ""))
    admin_link = ""

    if session.get("admin"):
        admin_link = '<a href="/admin">Admin Panel</a>'

    nav = f"""
    <header>
        <a class="logo" href="/">💎 Diamond House</a>
        <nav>
            <a href="/">Home</a>
            <a href="/my-orders">My Orders</a>
            <a href="/notifications">Notifications</a>
            {admin_link}
            {"<a href='/logout'>Logout</a>" if session.get("user_id") else "<a href='/login'>Login</a><a href='/register'>Register</a>"}
            {"<a href='/admin/logout'>Admin Logout</a>" if session.get("admin") else "<a href='/admin/login'>Admin</a>"}
        </nav>
    </header>
    """

    message_html = ""
    messages = session.pop("_messages", [])

    for category, message in messages:
        message_html += (
            f'<div class="notice {escape(category)}">'
            f'{escape(message)}</div>'
        )

    footer = """
    <footer>
        <p>💎 Diamond House</p>
        <p>Your Trusted Gaming Top-Up Store</p>
        <p>© 2026 Diamond House. All Rights Reserved.</p>
    </footer>
    """

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>{escape(title)} - Diamond House</title>
        <style>{CSS}</style>
    </head>
    <body>
        {nav}
        <main class="container">
            {message_html}
            {body}
        </main>
        {footer}
    </body>
    </html>
    """


def message(category, text):
    messages = session.get("_messages", [])
    messages.append((category, text))
    session["_messages"] = messages


def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            message("error", "প্রথমে লগইন করুন।")
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper


def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin_login"))
        return func(*args, **kwargs)
    return wrapper


# =====================================================
# HOME PAGE
# =====================================================

@app.route("/")
def home():
    games = [
        ("PUBG Mobile", "🎯", "PUBG Mobile UC"),
        ("Free Fire", "🔥", "Free Fire Diamonds"),
        ("FC Mobile", "⚽", "FC Mobile Points"),
        ("eFootball", "🏆", "eFootball Coins"),
        ("Minecraft", "⛏️", "Minecraft"),
        ("Mobile Legends", "⚔️", "Mobile Legends Diamonds")
    ]

    cards = ""

    for game, icon, subtitle in games:
        cards += f"""
        <a href="/game/{game.replace(' ', '_')}" class="game-card">
            <div class="game-icon">{icon}</div>
            <h3>{escape(game)}</h3>
            <p class="small">{escape(subtitle)}</p>
            <span class="btn">View Packages</span>
        </a>
        """

    notice = escape(get_setting("notice", ""))

    body = f"""
    <section class="hero">
        <h1>💎 Diamond House</h1>
        <p>Your Trusted Gaming Top-Up Store</p>
        <p>Fast Service | Easy Order | Secure Account</p>
        <a class="btn" href="#games">Explore Games</a>
    </section>

    <div class="notice">{notice}</div>

    <h2 id="games">🎮 Select Your Game</h2>
    <div class="grid">{cards}</div>

    <div class="card" style="margin-top:25px">
        <h2>📞 Contact Us</h2>
        <p>WhatsApp: {escape(get_setting("whatsapp", "Not Set"))}</p>
        <p>Facebook: {escape(get_setting("facebook", "Not Set"))}</p>
        <p>Contact: {escape(get_setting("contact", "Not Set"))}</p>
    </div>
    """

    return page("Home", body)


# =====================================================
# REGISTER
# =====================================================

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if len(username) < 3:
            message("error", "Username কমপক্ষে ৩ অক্ষরের হতে হবে।")
            return redirect(url_for("register"))

        if len(password) < 6:
            message("error", "Password কমপক্ষে ৬ অক্ষরের হতে হবে।")
            return redirect(url_for("register"))

        conn = get_db()

        try:
            conn.execute("""
                INSERT INTO users (username, email, password, created)
                VALUES (?, ?, ?, ?)
            """, (
                username,
                email,
                generate_password_hash(password),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))

            conn.commit()
            message("success", "Account তৈরি হয়েছে। এখন Login করুন।")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            message("error", "এই Username আগে থেকেই আছে।")

        finally:
            conn.close()

    body = """
    <div class="card">
        <h2>📝 Create Account</h2>
        <form method="POST">
            <label>Username</label>
            <input name="username" required minlength="3">

            <label>Email (Optional)</label>
            <input type="email" name="email">

            <label>Password</label>
            <input type="password" name="password" required minlength="6">

            <button type="submit">Register</button>
        </form>
        <p>Already have an account? <a href="/login">Login</a></p>
    </div>
    """

    return page("Register", body)


# =====================================================
# LOGIN
# =====================================================

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username=?",
            (username,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]

            message("success", "Login successful!")
            return redirect(url_for("home"))

        message("error", "Username অথবা Password ভুল।")

    body = """
    <div class="card">
        <h2>🔐 Login</h2>
        <form method="POST">
            <label>Username</label>
            <input name="username" required>

            <label>Password</label>
            <input type="password" name="password" required>

            <button type="submit">Login</button>
        </form>
        <p>Don't have an account? <a href="/register">Register</a></p>
    </div>
    """

    return page("Login", body)


# =====================================================
# LOGOUT
# =====================================================

@app.route("/logout")
def logout():
    session.clear()
    message("success", "আপনি Logout করেছেন।")
    return redirect(url_for("home"))


# =====================================================
# GAME PACKAGES
# =====================================================

@app.route("/game/<game_name>")
def game_page(game_name):
    game = game_name.replace("_", " ")

    conn = get_db()
    packages = conn.execute("""
        SELECT * FROM packages
        WHERE game=? AND active=1
        ORDER BY price ASC
    """, (game,)).fetchall()
    conn.close()

    if not packages:
        message("error", "এই গেমের কোনো Package পাওয়া যায়নি।")
        return redirect(url_for("home"))

    rows = ""

    for item in packages:
        rows += f"""
        <div class="card">
            <h3>{escape(item['package_name'])}</h3>
            <p class="price">৳ {item['price']}</p>
            <a class="btn" href="/order/{item['id']}">Buy Now</a>
        </div>
        """

    body = f"""
    <h2>🎮 {escape(game)}</h2>
    <p class="small">আপনার পছন্দের Package নির্বাচন করুন।</p>
    {rows}
    """

    return page(game, body)


# =====================================================
# CREATE ORDER
# =====================================================

@app.route("/order/<int:package_id>", methods=["GET", "POST"])
@login_required
def create_order(package_id):
    conn = get_db()

    package = conn.execute("""
        SELECT * FROM packages
        WHERE id=? AND active=1
    """, (package_id,)).fetchone()

    conn.close()

    if not package:
        message("error", "Package পাওয়া যায়নি।")
        return redirect(url_for("home"))

    if request.method == "POST":
        player_uid = request.form.get("player_uid", "").strip()
        payment_method = request.form.get("payment_method", "").strip()
        transaction_id = request.form.get("transaction_id", "").strip()
        sender_number = request.form.get("sender_number", "").strip()

        allowed_methods = ["bKash", "Nagad", "Rocket"]

        if not player_uid or not transaction_id:
            message("error", "সব তথ্য পূরণ করুন।")
            return redirect(url_for("create_order", package_id=package_id))

        if payment_method not in allowed_methods:
            message("error", "সঠিক Payment Method নির্বাচন করুন।")
            return redirect(url_for("create_order", package_id=package_id))

        order_code = "DH-" + uuid.uuid4().hex[:8].upper()

        conn = get_db()

        conn.execute("""
            INSERT INTO orders (
                order_code, user_id, game, package, price,
                player_uid, payment_method, transaction_id,
                status, created, sender_number
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            order_code,
            session["user_id"],
            package["game"],
            package["package_name"],
            package["price"],
            player_uid,
            payment_method,
            transaction_id,
            "Pending",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            sender_number
        ))

        conn.commit()
        conn.close()

        message(
            "success",
            "Order জমা হয়েছে। Order ID: " + order_code
        )

        return redirect(url_for("my_orders"))

    bkash = escape(get_setting("bkash"))
    nagad = escape(get_setting("nagad"))
    rocket = escape(get_setting("rocket"))

    body = f"""
    <div class="card">
        <h2>🛒 Confirm Your Order</h2>

        <h3>{escape(package['game'])}</h3>
        <p>{escape(package['package_name'])}</p>
        <p class="price">৳ {package['price']}</p>

        <hr>

        <h3>Payment Information</h3>
        <p>bKash: <b>{bkash}</b></p>
        <p>Nagad: <b>{nagad}</b></p>
        <p>Rocket: <b>{rocket}</b></p>

        <p class="small">
            Payment করার আগে নম্বরটি যাচাই করুন।
            PIN বা OTP কখনো এখানে লিখবেন না।
        </p>

        <hr>

        <form method="POST">
            <label>Player ID / UID</label>
            <input name="player_uid" required>

            <label>Payment Method</label>
            <select name="payment_method" required>
                <option value="">Select Payment</option>
                <option value="bKash">bKash</option>
                <option value="Nagad">Nagad</option>
                <option value="Rocket">Rocket</option>
            </select>

            <label>আপনার যে নম্বর থেকে Payment করেছেন</label>
            <input name="sender_number" required>

            <label>Transaction ID (TrxID)</label>
            <input name="transaction_id" required>

            <button type="submit">Submit Order</button>
        </form>
    </div>
    """

    return page("Create Order", body)


# =====================================================
# MY ORDERS
# =====================================================

@app.route("/my-orders")
@login_required
def my_orders():
    conn = get_db()

    orders = conn.execute("""
        SELECT * FROM orders
        WHERE user_id=?
        ORDER BY id DESC
    """, (session["user_id"],)).fetchall()

    conn.close()

    rows = ""

    for order in orders:
        rows += f"""
        <tr>
            <td>{escape(order['order_code'] or '')}</td>
            <td>{escape(order['game'] or '')}</td>
            <td>{escape(order['package'] or '')}</td>
            <td>৳ {order['price']}</td>
            <td class="status">{escape(order['status'] or '')}</td>
            <td>{escape(order['created'] or '')}</td>
        </tr>
        """

    if not rows:
        rows = "<tr><td colspan='6'>আপনার কোনো Order নেই।</td></tr>"

    body = f"""
    <h2>📦 My Orders</h2>
    <div class="card table-wrap">
        <table>
            <tr>
                <th>Order ID</th>
                <th>Game</th>
                <th>Package</th>
                <th>Price</th>
                <th>Status</th>
                <th>Date</th>
            </tr>
            {rows}
        </table>
    </div>
    """

    return page("My Orders", body)


# =====================================================
# NOTIFICATIONS
# =====================================================

@app.route("/notifications")
@login_required
def notifications():
    conn = get_db()

    items = conn.execute("""
        SELECT * FROM notifications
        WHERE user_id=?
        ORDER BY id DESC
    """, (session["user_id"],)).fetchall()

    conn.execute("""
        UPDATE notifications SET seen=1
        WHERE user_id=?
    """, (session["user_id"],))

    conn.commit()
    conn.close()

    rows = ""

    for item in items:
        rows += f"""
        <div class="card">
            <p>{escape(item['message'])}</p>
            <small class="small">{escape(item['created'])}</small>
        </div>
        """

    if not rows:
        rows = "<div class='card'>কোনো Notification নেই।</div>"

    return page("Notifications", "<h2>🔔 Notifications</h2>" + rows)


# =====================================================
# ADMIN LOGIN
# =====================================================

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if (
            secrets.compare_digest(username, ADMIN_USERNAME)
            and secrets.compare_digest(password, ADMIN_PASSWORD)
        ):
            session.clear()
            session["admin"] = True
            session["admin_username"] = username

            message("success", "Admin Login Successful!")
            return redirect(url_for("admin"))

        message("error", "Admin Username অথবা Password ভুল।")

    body = """
    <div class="card">
        <h2>🔐 Admin Login</h2>
        <form method="POST">
            <label>Admin Username</label>
            <input name="username" required>

            <label>Admin Password</label>
            <input type="password" name="password" required>

            <button type="submit">Admin Login</button>
        </form>
    </div>
    """

    return page("Admin Login", body)


# =====================================================
# ADMIN LOGOUT
# =====================================================

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    session.pop("admin_username", None)
    message("success", "Admin Logout Successful!")
    return redirect(url_for("home"))


# =====================================================
# ADMIN DASHBOARD
# =====================================================

@app.route("/admin")
@admin_required
def admin():
    conn = get_db()

    total_users = conn.execute(
        "SELECT COUNT(*) AS total FROM users"
    ).fetchone()["total"]

    total_orders = conn.execute(
        "SELECT COUNT(*) AS total FROM orders"
    ).fetchone()["total"]

    pending_orders = conn.execute(
        "SELECT COUNT(*) AS total FROM orders WHERE status='Pending'"
    ).fetchone()["total"]

    completed_orders = conn.execute(
        "SELECT COUNT(*) AS total FROM orders WHERE status='Completed'"
    ).fetchone()["total"]

    orders = conn.execute("""
        SELECT orders.*, users.username
        FROM orders
        LEFT JOIN users ON orders.user_id=users.id
        ORDER BY orders.id DESC
        LIMIT 100
    """).fetchall()

    conn.close()

    rows = ""

    for order in orders:
        rows += f"""
        <tr>
            <td>{escape(order['order_code'] or '')}</td>
            <td>{escape(order['username'] or 'Unknown')}</td>
            <td>{escape(order['game'] or '')}</td>
            <td>{escape(order['package'] or '')}</td>
            <td>৳ {order['price']}</td>
            <td>{escape(order['player_uid'] or '')}</td>
            <td>{escape(order['payment_method'] or '')}</td>
            <td>{escape(order['sender_number'] or '')}</td>
            <td>{escape(order['transaction_id'] or '')}</td>
            <td class="status">{escape(order['status'] or '')}</td>
            <td>
                <form method="POST" action="/admin/order-status/{order['id']}">
                    <select name="status">
                        <option>Pending</option>
                        <option>Processing</option>
                        <option>Completed</option>
                        <option>Rejected</option>
                    </select>
                    <button type="submit">Update</button>
                </form>
            </td>
        </tr>
        """

    if not rows:
        rows = "<tr><td colspan='11'>কোনো Order নেই।</td></tr>"

    body = f"""
    <h2>⚙️ Admin Dashboard</h2>

    <div class="grid">
        <div class="card">
            <h3>Total Users</h3>
            <h2>{total_users}</h2>
        </div>

        <div class="card">
            <h3>Total Orders</h3>
            <h2>{total_orders}</h2>
        </div>

        <div class="card">
            <h3>Pending Orders</h3>
            <h2>{pending_orders}</h2>
        </div>

        <div class="card">
            <h3>Completed Orders</h3>
            <h2>{completed_orders}</h2>
        </div>
    </div>

    <div class="card">
        <h3>Admin Options</h3>
        <a class="btn" href="/admin/packages">Manage Packages</a>
        <a class="btn" href="/admin/settings">Website Settings</a>
        <a class="btn" href="/admin/users">Manage Users</a>
    </div>

    <h2>📦 All Orders</h2>

    <div class="card table-wrap">
        <table>
            <tr>
                <th>Order ID</th>
                <th>Customer</th>
                <th>Game</th>
                <th>Package</th>
                <th>Price</th>
                <th>Player UID</th>
                <th>Payment</th>
                <th>Sender</th>
                <th>TrxID</th>
                <th>Status</th>
                <th>Update</th>
            </tr>
            {rows}
        </table>
    </div>
    """

    return page("Admin Dashboard", body)


# =====================================================
# UPDATE ORDER STATUS
# =====================================================

@app.route("/admin/order-status/<int:order_id>", methods=["POST"])
@admin_required
def update_order_status(order_id):
    status = request.form.get("status", "")

    allowed = ["Pending", "Processing", "Completed", "Rejected"]

    if status not in allowed:
        message("error", "Invalid Status")
        return redirect(url_for("admin"))

    conn = get_db()

    order = conn.execute(
        "SELECT * FROM orders WHERE id=?",
        (order_id,)
    ).fetchone()

    if not order:
        conn.close()
        message("error", "Order পাওয়া যায়নি।")
        return redirect(url_for("admin"))

    conn.execute(
        "UPDATE orders SET status=? WHERE id=?",
        (status, order_id)
    )

    conn.execute("""
        INSERT INTO notifications (user_id, message, created, seen)
        VALUES (?, ?, ?, 0)
    """, (
        order["user_id"],
        "আপনার Order " + order["order_code"] + " এর Status: " + status,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    conn.commit()
    conn.close()

    message("success", "Order Status Update হয়েছে।")
    return redirect(url_for("admin"))


# =====================================================
# ADMIN PACKAGE MANAGEMENT
# =====================================================

@app.route("/admin/packages", methods=["GET", "POST"])
@admin_required
def admin_packages():
    if request.method == "POST":
        game = request.form.get("game", "").strip()
        package_name = request.form.get("package_name", "").strip()
        price = request.form.get("price", "").strip()

        try:
            price_value = float(price)

            if price_value <= 0:
                raise ValueError()

            if not game or not package_name:
                raise ValueError()

        except ValueError:
            message("error", "সঠিক Game, Package এবং Price দিন।")
            return redirect(url_for("admin_packages"))

        conn = get_db()

        existing = conn.execute("""
            SELECT id FROM packages
            WHERE game=? AND package_name=?
        """, (game, package_name)).fetchone()

        if existing:
            conn.execute("""
                UPDATE packages
                SET price=?, active=1
                WHERE id=?
            """, (price_value, existing["id"]))
        else:
            conn.execute("""
                INSERT INTO packages (game, package_name, price, active)
                VALUES (?, ?, ?, 1)
            """, (game, package_name, price_value))

        conn.commit()
        conn.close()

        message("success", "Package Save হয়েছে।")
        return redirect(url_for("admin_packages"))

    conn = get_db()
    packages = conn.execute("""
        SELECT * FROM packages ORDER BY game, price
    """).fetchall()
    conn.close()

    rows = ""

    for item in packages:
        active_text = "Active" if item["active"] else "Inactive"

        rows += f"""
        <tr>
            <td>{item['id']}</td>
            <td>{escape(item['game'])}</td>
            <td>{escape(item['package_name'])}</td>
            <td>৳ {item['price']}</td>
            <td>{active_text}</td>
            <td>
                <form method="POST" action="/admin/package-toggle/{item['id']}">
                    <button type="submit">Toggle</button>
                </form>
                <form method="POST" action="/admin/package-delete/{item['id']}"
                      onsubmit="return confirm('Delete this package?')">
                    <button class="btn-danger" type="submit">Delete</button>
                </form>
            </td>
        </tr>
        """

    body = f"""
    <h2>📦 Manage Packages</h2>

    <div class="card">
        <h3>Add / Update Package</h3>

        <form method="POST">
            <label>Game</label>
            <select name="game" required>
                <option>PUBG Mobile</option>
                <option>Free Fire</option>
                <option>FC Mobile</option>
                <option>eFootball</option>
                <option>Minecraft</option>
                <option>Mobile Legends</option>
            </select>

            <label>Package Name</label>
            <input name="package_name" placeholder="Example: 100 Diamonds" required>

            <label>Price (BDT)</label>
            <input type="number" step="0.01" min="1" name="price" required>

            <button type="submit">Save Package</button>
        </form>
    </div>

    <div class="card table-wrap">
        <table>
            <tr>
                <th>ID</th>
                <th>Game</th>
                <th>Package</th>
                <th>Price</th>
                <th>Status</th>
                <th>Action</th>
            </tr>
            {rows}
        </table>
    </div>

    <a class="btn btn-secondary" href="/admin">Back to Dashboard</a>
    """

    return page("Manage Packages", body)


# =====================================================
# TOGGLE PACKAGE
# =====================================================

@app.route("/admin/package-toggle/<int:package_id>", methods=["POST"])
@admin_required
def package_toggle(package_id):
    conn = get_db()

    item = conn.execute(
        "SELECT * FROM packages WHERE id=?",
        (package_id,)
    ).fetchone()

    if item:
        new_status = 0 if item["active"] else 1

        conn.execute(
            "UPDATE packages SET active=? WHERE id=?",
            (new_status, package_id)
        )

        conn.commit()
        message("success", "Package Status পরিবর্তন হয়েছে।")

    conn.close()
    return redirect(url_for("admin_packages"))


# =====================================================
# DELETE PACKAGE
# =====================================================

@app.route("/admin/package-delete/<int:package_id>", methods=["POST"])
@admin_required
def package_delete(package_id):
    conn = get_db()

    conn.execute(
        "DELETE FROM packages WHERE id=?",
        (package_id,)
    )

    conn.commit()
    conn.close()

    message("success", "Package Delete হয়েছে।")
    return redirect(url_for("admin_packages"))


# =====================================================
# ADMIN SETTINGS
# =====================================================

@app.route("/admin/settings", methods=["GET", "POST"])
@admin_required
def admin_settings():
    if request.method == "POST":
        fields = [
            "site_name",
            "site_description",
            "bkash",
            "nagad",
            "rocket",
            "whatsapp",
            "facebook",
            "contact",
            "notice"
        ]

        for field in fields:
            save_setting(field, request.form.get(field, "").strip())

        message("success", "Website Settings Save হয়েছে।")
        return redirect(url_for("admin_settings"))

    names = [
        "site_name",
        "site_description",
        "bkash",
        "nagad",
        "rocket",
        "whatsapp",
        "facebook",
        "contact",
        "notice"
    ]

    labels = {
        "site_name": "Website Name",
        "site_description": "Website Description",
        "bkash": "bKash Number",
        "nagad": "Nagad Number",
        "rocket": "Rocket Number",
        "whatsapp": "WhatsApp Number / Link",
        "facebook": "Facebook Page Link",
        "contact": "Contact Information",
        "notice": "Homepage Notice"
    }

    fields_html = ""

    for name in names:
        value = escape(get_setting(name, ""))

        fields_html += f"""
        <label>{labels[name]}</label>
        <input name="{name}" value="{value}">
        """

    body = f"""
    <h2>⚙️ Website Settings</h2>

    <div class="card">
        <form method="POST">
            {fields_html}
            <button type="submit">Save Settings</button>
        </form>
    </div>

    <a class="btn btn-secondary" href="/admin">Back to Dashboard</a>
    """

    return page("Website Settings", body)


# =====================================================
# ADMIN USER MANAGEMENT
# =====================================================

@app.route("/admin/users")
@admin_required
def admin_users():
    conn = get_db()

    users = conn.execute("""
        SELECT id, username, email, created
        FROM users
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    rows = ""

    for user in users:
        rows += f"""
        <tr>
            <td>{user['id']}</td>
            <td>{escape(user['username'])}</td>
            <td>{escape(user['email'] or '')}</td>
            <td>{escape(user['created'] or '')}</td>
        </tr>
        """

    if not rows:
        rows = "<tr><td colspan='4'>কোনো User নেই।</td></tr>"

    body = f"""
    <h2>👥 Manage Users</h2>

    <div class="card table-wrap">
        <table>
            <tr>
                <th>ID</th>
                <th>Username</th>
                <th>Email</th>
                <th>Created</th>
            </tr>
            {rows}
        </table>
    </div>

    <a class="btn btn-secondary" href="/admin">Back to Dashboard</a>
    """

    return page("Manage Users", body)


# =====================================================
# ORDER TRACKING
# =====================================================

@app.route("/track", methods=["GET", "POST"])
def track_order():
    result = ""

    if request.method == "POST":
        order_code = request.form.get("order_code", "").strip()

        conn = get_db()
        order = conn.execute("""
            SELECT order_code, game, package, price, status, created
            FROM orders
            WHERE order_code=?
        """, (order_code,)).fetchone()
        conn.close()

        if order:
            result = f"""
            <div class="card">
                <h3>Order Found</h3>
                <p>Order ID: {escape(order['order_code'])}</p>
                <p>Game: {escape(order['game'])}</p>
                <p>Package: {escape(order['package'])}</p>
                <p>Price: ৳ {order['price']}</p>
                <p>Status: <span class="status">{escape(order['status'])}</span></p>
                <p>Date: {escape(order['created'])}</p>
            </div>
            """
        else:
            result = "<div class='notice error'>Order পাওয়া যায়নি।</div>"

    body = f"""
    <div class="card">
        <h2>🔎 Track Your Order</h2>
        <form method="POST">
            <label>Order ID</label>
            <input name="order_code" placeholder="DH-XXXXXXXX" required>
            <button type="submit">Track Order</button>
        </form>
    </div>
    {result}
    """

    return page("Track Order", body)


# =====================================================
# ERROR PAGES
# =====================================================

@app.errorhandler(404)
def page_not_found(error):
    body = """
    <div class="card">
        <h2>404 - Page Not Found</h2>
        <p>আপনি যে Page খুঁজছেন সেটি পাওয়া যায়নি।</p>
        <a class="btn" href="/">Go Home</a>
    </div>
    """
    return page("404", body), 404


@app.errorhandler(500)
def server_error(error):
    body = """
    <div class="card">
        <h2>500 - Server Error</h2>
        <p>Server-এ সমস্যা হয়েছে। Console-এর Error দেখুন।</p>
        <a class="btn" href="/">Go Home</a>
    </div>
    """
    return page("Server Error", body), 500


# =====================================================
# RUN SERVER
# =====================================================

if __name__ == "__main__":
    print("-----------------------------------")
    print("       DIAMOND HOUSE STARTED")
    print("-----------------------------------")
    print("Website: http://127.0.0.1:5000")
    print("Admin:   http://127.0.0.1:5000/admin/login")
    print("Admin Username:", ADMIN_USERNAME)
    print("Admin Password:", ADMIN_PASSWORD)
    print("-----------------------------------")

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )