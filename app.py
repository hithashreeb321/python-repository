from datetime import date, timedelta
from functools import wraps
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "change-this-secret-key-before-deployment"
DB_NAME = "library.db"
LOAN_DAYS = 14
FINE_PER_DAY = 2  # Change the fine amount here (₹ per late day)

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('librarian','student')),
            failed_attempts INTEGER NOT NULL DEFAULT 0,
            is_locked INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            total_copies INTEGER NOT NULL DEFAULT 1,
            available_copies INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS loans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            book_id INTEGER NOT NULL,
            borrow_date TEXT NOT NULL,
            due_date TEXT NOT NULL,
            return_date TEXT,
            fine REAL NOT NULL DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(book_id) REFERENCES books(id)
        );
        """)
        # Demo accounts. Change these passwords before using the app for real users.
        demo_users = [
            ("librarian", "library123", "librarian"),
            ("student1", "student123", "student"),
            ("student2", "student123", "student")
        ]
        for username, password, role in demo_users:
            db.execute(
                "INSERT OR IGNORE INTO users(username,password_hash,role) VALUES(?,?,?)",
                (username, generate_password_hash(password), role)
            )
        if db.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0:
            db.executemany(
                "INSERT INTO books(title,author,total_copies,available_copies) VALUES(?,?,?,?)",
                [
                    ("Wings of Fire", "A. P. J. Abdul Kalam", 3, 3),
                    ("The Guide", "R. K. Narayan", 2, 2),
                    ("Pride and Prejudice", "Jane Austen", 2, 2),
                    ("Introduction to Python", "Guido van Rossum", 4, 4),
                    ("Computer Networks", "Andrew S. Tanenbaum", 2, 2)
                ]
            )

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def librarian_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") != "librarian":
            abort(403)
        return view(*args, **kwargs)
    return wrapped

@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with get_db() as db:
            user = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            if user is None:
                flash("Incorrect username or password.", "danger")
            elif user["is_locked"]:
                flash("This account is blocked after 3 failed login attempts. Contact the librarian.", "danger")
            elif check_password_hash(user["password_hash"], password):
                db.execute("UPDATE users SET failed_attempts=0 WHERE id=?", (user["id"],))
                session.clear()
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                session["role"] = user["role"]
                return redirect(url_for("dashboard"))
            else:
                attempts = user["failed_attempts"] + 1
                locked = 1 if attempts >= 3 else 0
                db.execute(
                    "UPDATE users SET failed_attempts=?, is_locked=? WHERE id=?",
                    (attempts, locked, user["id"])
                )
                if locked:
                    flash("3 incorrect attempts. Your account is now blocked. Contact the librarian.", "danger")
                else:
                    flash(f"Incorrect password. Attempt {attempts} of 3.", "danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    with get_db() as db:
        books = db.execute("SELECT * FROM books ORDER BY title").fetchall()
        if session["role"] == "librarian":
            loans = db.execute("""
                SELECT loans.*, users.username, books.title
                FROM loans JOIN users ON users.id=loans.user_id
                JOIN books ON books.id=loans.book_id
                ORDER BY loans.id DESC
            """).fetchall()
            locked_users = db.execute(
                "SELECT id,username,failed_attempts FROM users WHERE is_locked=1"
            ).fetchall()
        else:
            loans = db.execute("""
                SELECT loans.*, books.title
                FROM loans JOIN books ON books.id=loans.book_id
                WHERE loans.user_id=? ORDER BY loans.id DESC
            """, (session["user_id"],)).fetchall()
            locked_users = []
    today = date.today()
    return render_template("dashboard.html", books=books, loans=loans,
                           locked_users=locked_users, today=today,
                           loan_days=LOAN_DAYS, fine_per_day=FINE_PER_DAY)

@app.route("/borrow/<int:book_id>", methods=["POST"])
@login_required
def borrow(book_id):
    if session["role"] != "student":
        abort(403)
    with get_db() as db:
        book = db.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
        if book is None:
            abort(404)
        already = db.execute("""
            SELECT id FROM loans
            WHERE user_id=? AND book_id=? AND return_date IS NULL
        """, (session["user_id"], book_id)).fetchone()
        if already:
            flash("You have already borrowed this book and have not returned it.", "warning")
        elif book["available_copies"] < 1:
            flash("This book is currently unavailable.", "danger")
        else:
            borrowed = date.today()
            due = borrowed + timedelta(days=LOAN_DAYS)
            db.execute("UPDATE books SET available_copies=available_copies-1 WHERE id=?", (book_id,))
            db.execute("""
                INSERT INTO loans(user_id,book_id,borrow_date,due_date)
                VALUES(?,?,?,?)
            """, (session["user_id"], book_id, borrowed.isoformat(), due.isoformat()))
            flash(f"Book borrowed successfully. Due date: {due.isoformat()}", "success")
    return redirect(url_for("dashboard"))

@app.route("/return/<int:loan_id>", methods=["POST"])
@login_required
def return_book(loan_id):
    with get_db() as db:
        loan = db.execute("SELECT * FROM loans WHERE id=?", (loan_id,)).fetchone()
        if loan is None:
            abort(404)
        if session["role"] != "librarian" and loan["user_id"] != session["user_id"]:
            abort(403)
        if loan["return_date"]:
            flash("This book has already been returned.", "warning")
        else:
            returned = date.today()
            due = date.fromisoformat(loan["due_date"])
            late_days = max(0, (returned - due).days)
            fine = late_days * FINE_PER_DAY
            db.execute(
                "UPDATE loans SET return_date=?, fine=? WHERE id=?",
                (returned.isoformat(), fine, loan_id)
            )
            db.execute("UPDATE books SET available_copies=available_copies+1 WHERE id=?", (loan["book_id"],))
            if fine:
                flash(f"Book returned. Late by {late_days} day(s). Fine: ₹{fine:.2f}.", "warning")
            else:
                flash("Book returned successfully. No late fine.", "success")
    return redirect(url_for("dashboard"))

@app.route("/add-book", methods=["POST"])
@librarian_required
def add_book():
    title = request.form.get("title", "").strip()
    author = request.form.get("author", "").strip()
    try:
        copies = int(request.form.get("copies", "1"))
    except ValueError:
        copies = 0
    if not title or not author or copies < 1:
        flash("Enter a title, author, and a copy count of at least 1.", "danger")
    else:
        with get_db() as db:
            db.execute(
                "INSERT INTO books(title,author,total_copies,available_copies) VALUES(?,?,?,?)",
                (title, author, copies, copies)
            )
        flash("Book added to the library.", "success")
    return redirect(url_for("dashboard"))

@app.route("/unlock/<int:user_id>", methods=["POST"])
@librarian_required
def unlock_user(user_id):
    with get_db() as db:
        db.execute(
            "UPDATE users SET failed_attempts=0,is_locked=0 WHERE id=? AND role='student'",
            (user_id,)
        )
    flash("Student account unlocked.", "success")
    return redirect(url_for("dashboard"))

@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403, message="You do not have permission to view this page."), 403

@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="The requested page or record was not found."), 404

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
