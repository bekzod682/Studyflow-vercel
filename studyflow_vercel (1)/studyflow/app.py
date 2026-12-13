import hashlib
import math
import os
import random
import secrets
from functools import wraps

from flask import (Flask, render_template, request, redirect, url_for,
                   session, g, flash, abort, jsonify, Response)
from werkzeug.security import generate_password_hash, check_password_hash

import dbcompat as dbc
from curriculum import CURRICULUM

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ON_VERCEL = bool(os.environ.get("VERCEL"))
# Локально — файл studyflow.db; на Vercel — PostgreSQL из DATABASE_URL (без неё база временная в /tmp)
DB_NAME = "/tmp/studyflow.db" if ON_VERCEL else os.path.join(BASE_DIR, "studyflow.db")

app = Flask(__name__, static_folder=os.path.join(BASE_DIR, "public", "static"))
app.secret_key = os.environ.get("SECRET_KEY") or (
    hashlib.sha256(("studyflow:" + dbc.DATABASE_URL).encode()).hexdigest() if dbc.DATABASE_URL else "dev-only-change-me")
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024   # загрузка картинок NFT до 2 МБ
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = ON_VERCEL

# Единственный аккаунт, который выдаёт и снимает права админа (становится админом автоматически).
OWNER_USERNAME = "armLEGEND_777"

COINS_PER_CORRECT = 2      # токенов за каждый верный ответ в мини-тесте (только за улучшение лучшего результата)
XP_PER_CORRECT = 5
PASS_RATIO = 0.6           # доля верных ответов для зачёта урока
FEE_PERCENT = 5            # комиссия биржи с продавца

KIND_LABEL = {"intro": "Пиньинь", "words": "Слова", "grammar": "Грамматика",
              "review": "Повторение", "final": "Экзамен", "lesson": "Урок"}

# ---------------------------------------------------------------- THEMES

THEMES = {
    "cyber": {"name": "Кибер-ночь", "accent": "#6366f1", "light": False, "anim": False,
              "css": "radial-gradient(circle at 15% 15%, #1e1b4b 0%, #090d16 55%)"},
    "black": {"name": "Чёрный AMOLED", "accent": "#6366f1", "light": False, "anim": False, "css": "#000000"},
    "obsidian": {"name": "Обсидиан", "accent": "#818cf8", "light": False, "anim": False,
                 "css": "radial-gradient(ellipse at 50% -10%, rgba(99,102,241,.24), transparent 55%), radial-gradient(ellipse at 100% 100%, rgba(236,72,153,.10), transparent 50%), #050507"},
    "carbon": {"name": "Карбон", "accent": "#38bdf8", "light": False, "anim": False,
               "css": "repeating-linear-gradient(45deg, rgba(255,255,255,.035) 0 2px, transparent 2px 6px), linear-gradient(180deg, #151517, #08080a)"},
    "graphite": {"name": "Графит", "accent": "#a3e635", "light": False, "anim": False,
                 "css": "linear-gradient(160deg, #1f2023 0%, #0c0c0e 100%)"},
    "grid": {"name": "Тёмная сетка", "accent": "#22d3ee", "light": False, "anim": False,
             "css": "linear-gradient(rgba(255,255,255,.045) 1px, transparent 1px) 0 0 / 40px 40px, linear-gradient(90deg, rgba(255,255,255,.045) 1px, transparent 1px) 0 0 / 40px 40px, radial-gradient(ellipse at 50% 0%, #14213d, #05070d 70%)"},
    "midnight": {"name": "Полночь", "accent": "#60a5fa", "light": False, "anim": False,
                 "css": "linear-gradient(180deg, #0b1020, #020308)"},
    "aurora": {"name": "Северное сияние", "accent": "#22c55e", "light": False, "anim": True,
               "css": "radial-gradient(ellipse at 20% 10%, rgba(34,197,94,.5), transparent 50%), radial-gradient(ellipse at 80% 20%, rgba(56,189,248,.45), transparent 55%), radial-gradient(ellipse at 50% 95%, rgba(168,85,247,.4), transparent 60%), #050816"},
    "dawn": {"name": "Рассвет", "accent": "#fb923c", "light": False, "anim": True,
             "css": "linear-gradient(120deg, #0f172a, #312e81, #7c2d12, #0f172a)"},
    "galaxy": {"name": "Галактика", "accent": "#a78bfa", "light": False, "anim": False,
               "css": "radial-gradient(1px 1px at 20px 30px, #fff, transparent) 0 0 / 200px 200px, radial-gradient(1.5px 1.5px at 120px 80px, #cbd5ff, transparent) 0 0 / 200px 200px, radial-gradient(1px 1px at 70px 150px, #fff, transparent) 0 0 / 200px 200px, radial-gradient(2px 2px at 160px 20px, #e9d5ff, transparent) 0 0 / 200px 200px, radial-gradient(ellipse at 70% 20%, #3b1d6e 0%, transparent 60%), radial-gradient(ellipse at 20% 80%, #0b3b6b 0%, transparent 55%), #03030b"},
    "sakura": {"name": "Сакура", "accent": "#f472b6", "light": False, "anim": False,
               "css": "radial-gradient(circle at 80% 15%, #831843 0%, transparent 55%), radial-gradient(circle at 15% 85%, #4a044e 0%, transparent 55%), #12060d"},
    "lava": {"name": "Лава", "accent": "#f97316", "light": False, "anim": False,
             "css": "radial-gradient(circle at 50% 115%, #ea580c 0%, #7f1d1d 35%, #0c0505 75%)"},
    "forest": {"name": "Лесной туман", "accent": "#34d399", "light": False, "anim": False,
               "css": "linear-gradient(160deg, #052e16 0%, #14532d 45%, #022c22 100%)"},
    "matrix": {"name": "Матрица", "accent": "#22c55e", "light": False, "anim": False,
               "css": "repeating-linear-gradient(0deg, rgba(0,255,100,.06) 0 2px, transparent 2px 4px), linear-gradient(180deg, #000 0%, #001a0a 100%)"},
    "emerald": {"name": "Изумрудный дзен", "accent": "#10b981", "light": False, "anim": False,
                "css": "radial-gradient(circle at 20% 20%, #064e3b 0%, #050b09 60%)"},
    "sunset": {"name": "Закат Марса", "accent": "#fb923c", "light": False, "anim": False,
               "css": "radial-gradient(circle at 80% 10%, #7c2d12 0%, #0f0706 60%)"},
    "ocean": {"name": "Глубокий океан", "accent": "#38bdf8", "light": False, "anim": False,
              "css": "radial-gradient(circle at 50% 0%, #0c4a6e 0%, #040911 65%)"},
    "royal": {"name": "Императорский пурпур", "accent": "#a855f7", "light": False, "anim": False,
              "css": "radial-gradient(circle at 10% 80%, #4c1d95 0%, #090512 60%)"},
    "white": {"name": "Чистый белый", "accent": "#4f46e5", "light": True, "anim": False, "css": "#ffffff"},
    "sky": {"name": "Светлое небо", "accent": "#0284c7", "light": True, "anim": False,
            "css": "linear-gradient(180deg, #e0f2fe 0%, #f8fafc 60%)"},
    "inno": {"name": "Inno светлый", "accent": "#0b0b0f", "light": True, "anim": False, "css": "#eeeef2"},
}
UI_STYLES = {"studyflow": "StudyFlow (стеклянный, тёмный)", "inno": "Inno (светлый, как у учебных порталов)"}
GRADES = [f"{i} класс" for i in range(1, 12)] + ["Студент", "Другое"]
AVATARS = ["🙂", "😎", "🤓", "🦊", "🐼", "🐯", "🦁", "🐸", "🐧", "🦄", "🐉", "🚀", "⚡", "🔥", "🌟", "🎯"]
DEFAULT_THEME = "cyber"

RARITIES = {"Обычная": "common", "Редкая": "rare", "Эпическая": "epic",
            "Легендарная": "legendary", "Мифическая": "mythic"}

# Стартовые карточки (создаются, если таблица пуста). Тираж ограничен.
DEFAULT_CARDS = [
    ("nft_dragon", "Золотой Дракон HSK", "Легендарная", 300, "🐉", "Символ мастерства в китайском языке", 10),
    ("nft_crown", "Корона Оксфорда", "Эпическая", 200, "👑", "За безупречный английский уровня C2", 25),
    ("nft_phoenix", "Феникс Сервантеса", "Редкая", 150, "🔥", "Огненная страсть к испанскому", 50),
    ("nft_infinity", "Кристалл Бесконечности", "Мифическая", 500, "💎", "Высший разум математики", 5),
    ("nft_scroll", "Древний Свиток", "Обычная", 50, "📜", "Первые шаги полиглота", 100),
]

# ---------------------------------------------------------------- DATABASE

def get_db():
    if "db" not in g:
        g.db = dbc.connect(DB_NAME)
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = dbc.connect(DB_NAME)
    if dbc.USE_PG:
        db.execute("SELECT pg_advisory_xact_lock(727)")   # несколько холодных стартов Vercel не ломают друг друга
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        xp INTEGER NOT NULL DEFAULT 0,
        coins INTEGER NOT NULL DEFAULT 0,
        theme TEXT NOT NULL DEFAULT 'cyber',
        is_admin INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS progress (
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        subject TEXT NOT NULL, level TEXT NOT NULL, lesson INTEGER NOT NULL,
        PRIMARY KEY (user_id, subject, level, lesson)
    );
    CREATE TABLE IF NOT EXISTS quiz_results (
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        subject TEXT NOT NULL, level TEXT NOT NULL, lesson INTEGER NOT NULL,
        best INTEGER NOT NULL, total INTEGER NOT NULL,
        PRIMARY KEY (user_id, subject, level, lesson)
    );
    CREATE TABLE IF NOT EXISTS friends (
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        friend_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        PRIMARY KEY (user_id, friend_id)
    );
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        receiver_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        body TEXT NOT NULL,
        created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS news (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL, content TEXT NOT NULL,
        author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS nft_cards (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL, rarity TEXT NOT NULL, price INTEGER NOT NULL,
        icon TEXT NOT NULL, descr TEXT NOT NULL DEFAULT '',
        supply INTEGER NOT NULL, minted INTEGER NOT NULL DEFAULT 0,
        created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS nft_owned (
        card_id TEXT NOT NULL REFERENCES nft_cards(id) ON DELETE CASCADE,
        serial INTEGER NOT NULL,
        owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        PRIMARY KEY (card_id, serial)
    );
    CREATE TABLE IF NOT EXISTS listings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        card_id TEXT NOT NULL, serial INTEGER NOT NULL,
        seller_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        price INTEGER NOT NULL,
        created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (card_id, serial),
        FOREIGN KEY (card_id, serial) REFERENCES nft_owned(card_id, serial) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS nft_images (
        card_id TEXT PRIMARY KEY REFERENCES nft_cards(id) ON DELETE CASCADE,
        mime TEXT NOT NULL, data BLOB NOT NULL
    );
    CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        card_id TEXT NOT NULL, serial INTEGER NOT NULL,
        seller_id INTEGER, buyer_id INTEGER, price INTEGER NOT NULL,
        created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    """)
    # Миграции: добавляем новые столбцы в старые базы
    def ensure(table, col, ddl):
        if col in dbc.columns(db, table):
            return False
        db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
        return True
    ensure("users", "is_admin", "INTEGER NOT NULL DEFAULT 0")
    ensure("users", "style", "TEXT NOT NULL DEFAULT 'studyflow'")
    ensure("users", "avatar", "TEXT NOT NULL DEFAULT '🙂'")
    ensure("users", "bio", "TEXT NOT NULL DEFAULT ''")
    ensure("users", "full_name", "TEXT NOT NULL DEFAULT ''")
    ensure("users", "grade", "TEXT NOT NULL DEFAULT ''")
    if ensure("messages", "is_read", "INTEGER NOT NULL DEFAULT 0"):
        db.execute("UPDATE messages SET is_read = 1")
    ensure("nft_cards", "image", "TEXT NOT NULL DEFAULT ''")
    db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    if not db.execute("SELECT 1 FROM meta WHERE key = 'inno_default'").fetchone():
        db.execute("UPDATE users SET style = 'inno', theme = 'white'")
        db.execute("INSERT INTO meta (key, value) VALUES ('inno_default', '1')")
    db.execute("UPDATE users SET is_admin = 1 WHERE username = ?", (OWNER_USERNAME,))
    # Стартовые NFT-карточки
    if db.execute("SELECT COUNT(*) FROM nft_cards").fetchone()[0] == 0:
        db.executemany("INSERT INTO nft_cards (id, name, rarity, price, icon, descr, supply) VALUES (?,?,?,?,?,?,?)",
                       DEFAULT_CARDS)
    # Миграция: старые покупки (таблица purchases) -> нумерованные копии
    has_old = None if dbc.USE_PG else db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='purchases'").fetchone()
    if has_old and db.execute("SELECT COUNT(*) FROM nft_owned").fetchone()[0] == 0:
        for uid, nid in db.execute("SELECT user_id, nft_id FROM purchases").fetchall():
            card = db.execute("SELECT minted FROM nft_cards WHERE id = ?", (nid,)).fetchone()
            if card:
                db.execute("INSERT INTO nft_owned (card_id, serial, owner_id) VALUES (?,?,?)", (nid, card[0] + 1, uid))
                db.execute("UPDATE nft_cards SET minted = minted + 1 WHERE id = ?", (nid,))
        db.execute("UPDATE nft_cards SET supply = minted WHERE minted > supply")
    # Картинки NFT, загруженные раньше в папку static/nft, переносим в базу
    for card in db.execute("SELECT id, image FROM nft_cards WHERE image != '' AND image NOT IN ('image/png', 'image/jpeg', 'image/gif', 'image/webp')").fetchall():
        for folder in (os.path.join(BASE_DIR, "public", "static", "nft"), os.path.join(BASE_DIR, "static", "nft")):
            path = os.path.join(folder, card["image"])
            if os.path.exists(path):
                mime = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}.get(path.rsplit(".", 1)[-1], "image/png")
                with open(path, "rb") as f:
                    db.execute("INSERT INTO nft_images (card_id, mime, data) VALUES (?, ?, ?)", (card["id"], mime, f.read()))
                db.execute("UPDATE nft_cards SET image = ? WHERE id = ?", (mime, card["id"]))
                break
    db.commit()
    db.close()

# ---------------------------------------------------------------- HELPERS

def current_user():
    uid = session.get("user_id")
    if uid is None:
        return None
    return get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()


def is_owner(user):
    return bool(user) and user["username"] == OWNER_USERNAME


def _guard(check):
    def deco(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if user is None:
                session.clear()
                return redirect(url_for("login"))
            if not check(user):
                abort(403)
            g.user = user
            return view(*args, **kwargs)
        return wrapped
    return deco


login_required = _guard(lambda u: True)
admin_required = _guard(lambda u: bool(u["is_admin"]))
owner_required = _guard(is_owner)


@app.context_processor
def inject_globals():
    user = current_user()
    theme = THEMES[user["theme"]] if user and user["theme"] in THEMES else THEMES[DEFAULT_THEME]
    unread = 0
    if user:
        unread = get_db().execute("SELECT COUNT(*) FROM messages WHERE receiver_id = ? AND is_read = 0",
                                  (user["id"],)).fetchone()[0]
    rail = None
    if user and user["style"] == "inno":
        db = get_db()
        rail = {"top": db.execute("SELECT username, avatar, xp FROM users WHERE is_admin = 0 ORDER BY xp DESC, username LIMIT 3").fetchall(),
                "passed": db.execute("SELECT COUNT(*) FROM progress WHERE user_id = ?", (user["id"],)).fetchone()[0]}
    return {
        "user": user,
        "rail": rail,
        "ui_style": user["style"] if user else "inno",
        "unread": unread,
        "is_owner": is_owner(user),
        "owner_name": OWNER_USERNAME,
        "temp_db": ON_VERCEL and not dbc.USE_PG,
        "infinite": bool(user and user["is_admin"]),     # у админа бесконечно токенов
        "player_level": (user["xp"] // 100 + 1) if user else None,
        "theme_css": theme["css"], "theme_light": theme["light"],
        "theme_anim": theme["anim"], "theme_accent": theme["accent"],
        "themes": THEMES,
        "rarity_cls": RARITIES,
        "kind_label": KIND_LABEL,
        "fee_percent": FEE_PERCENT,
        "coins_per": COINS_PER_CORRECT, "xp_per": XP_PER_CORRECT,
        "pass_ratio": PASS_RATIO,
    }


def charge(db, user, amount):
    """Списать токены. Админам токены не списываются (у них их бесконечно)."""
    if user["is_admin"]:
        return True
    cur = db.execute("UPDATE users SET coins = coins - ? WHERE id = ? AND coins >= ?",
                     (amount, user["id"], amount))
    return cur.rowcount == 1


def get_level(subject_id, level_id):
    subject = CURRICULUM.get(subject_id)
    level = subject["levels"].get(level_id) if subject else None
    if not level:
        abort(404)
    return subject, level


def get_lesson(level, num):
    for lesson in level["lessons"]:
        if lesson["num"] == num:
            return lesson
    abort(404)

# ---------------------------------------------------------------- QUIZ

LANG_NAME = {"cn": "китайски", "en": "английски", "es": "испански", "it": "итальянски", "fr": "французски"}


def _combos(lesson):
    return [(w, t) for w in lesson["words"] for t in (0, 1, 2) if t < 2 or w["p"]]


def record_result(db, user, subject_id, level_id, num, score, total):
    """Сохраняет лучший результат мини-теста и выдаёт награду только за улучшение."""
    row = db.execute("SELECT best FROM quiz_results WHERE user_id = ? AND subject = ? AND level = ? AND lesson = ?",
                     (user["id"], subject_id, level_id, num)).fetchone()
    old = row["best"] if row else 0
    gain = max(0, score - old)
    if row is None:
        db.execute("INSERT INTO quiz_results (user_id, subject, level, lesson, best, total) VALUES (?,?,?,?,?,?)",
                   (user["id"], subject_id, level_id, num, score, total))
    elif score > old:
        db.execute("UPDATE quiz_results SET best = ?, total = ? WHERE user_id = ? AND subject = ? AND level = ? AND lesson = ?",
                   (score, total, user["id"], subject_id, level_id, num))
    coins, xp = gain * COINS_PER_CORRECT, gain * XP_PER_CORRECT
    if gain:
        db.execute("UPDATE users SET xp = xp + ?, coins = coins + ? WHERE id = ?", (xp, coins, user["id"]))
    passed = score >= pass_mark(total)
    if passed:
        db.execute("INSERT OR IGNORE INTO progress (user_id, subject, level, lesson) VALUES (?,?,?,?)",
                   (user["id"], subject_id, level_id, num))
    db.commit()
    return {"score": score, "total": total, "passed": passed, "coins": coins, "xp": xp}


def quiz_size(lesson):
    if lesson.get("quiz"):
        return len(lesson["quiz"])
    return min(lesson.get("quiz_len", 5), len(_combos(lesson)))


def pass_mark(total):
    return max(1, math.ceil(total * PASS_RATIO))


def _options(rnd, answer, wrong):
    opts = [answer] + list(wrong)
    rnd.shuffle(opts)
    return opts, opts.index(answer)


def build_quiz(level, lesson):
    rnd = random.Random()
    if lesson.get("quiz"):
        out = []
        for it in lesson["quiz"]:
            opts, ci = _options(rnd, it["a"], it["w"])
            out.append({"q": it["q"], "options": opts, "correct": ci})
        return out
    lang = level.get("lang")
    combos = _combos(lesson)
    rnd.shuffle(combos)
    out = []
    for w, t in combos[:quiz_size(lesson)]:
        if t == 0:
            q, key, ans = f"Что означает «{w['h']}»?", "r", w["r"]
        elif t == 1:
            q, key, ans = f"Как будет по-{LANG_NAME.get(lang, '')}: «{w['r']}»?", "h", w["h"]
        else:
            q = f"Как читается «{w['h']}»?" if lang == "cn" else f"Какая транскрипция у «{w['h']}»?"
            key, ans = "p", w["p"]
        pool = level["pool_s"] if w["k"] == "s" else level["pool_w"]
        cands = sorted({x[key] for x in pool if x[key] and x[key] != ans})
        if len(cands) < 8:
            cands = sorted({x[key] for x in level["pool_w"] + level["pool_s"] if x[key] and x[key] != ans})
        opts, ci = _options(rnd, ans, rnd.sample(cands, 3))
        out.append({"q": q, "options": opts, "correct": ci})
    return out

# ---------------------------------------------------------------- AUTH

@app.route("/")
def welcome():
    if session.get("user_id") and current_user():
        return redirect(url_for("languages"))
    return render_template("welcome.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        full_name = request.form.get("full_name", "").strip()[:40]
        grade = request.form.get("grade", "")
        grade = grade if grade in GRADES else ""
        if not (3 <= len(username) <= 20):
            flash("Логин должен быть от 3 до 20 символов.")
        elif len(password) < 6:
            flash("Пароль должен быть не короче 6 символов.")
        elif "password2" in request.form and request.form["password2"] != password:
            flash("Пароли не совпадают.")
        elif username.lower() == OWNER_USERNAME.lower() and username != OWNER_USERNAME:
            flash("Это имя зарезервировано.")
        else:
            db = get_db()
            try:
                cur = db.execute(
                    "INSERT INTO users (username, password_hash, is_admin, full_name, grade, style, theme) VALUES (?, ?, ?, ?, ?, 'inno', 'white')",
                    (username, generate_password_hash(password), 1 if username == OWNER_USERNAME else 0, full_name, grade))
                db.commit()
            except dbc.IntegrityError:
                db.rollback()
                flash("Это имя уже занято.")
            else:
                session.clear()
                session["user_id"] = cur.lastrowid
                session["onboarding"] = True
                return redirect(url_for("onboarding"))
    return render_template("register.html", grades=GRADES)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        row = get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if row and check_password_hash(row["password_hash"], password):
            session.clear()
            session["user_id"] = row["id"]
            return redirect(url_for("languages"))
        flash("Неверное имя или пароль.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("welcome"))

# ---------------------------------------------------------------- LEARNING
# languages.html -> levels.html -> lessons.html -> lesson.html -> test.html

@app.route("/languages")
@login_required
def languages():
    rows = get_db().execute(
        "SELECT subject, COUNT(*) AS n FROM progress WHERE user_id = ? GROUP BY subject", (g.user["id"],)).fetchall()
    done = {r["subject"]: r["n"] for r in rows}
    total = {sid: sum(len(lv["lessons"]) for lv in s["levels"].values()) for sid, s in CURRICULUM.items()}
    return render_template("languages.html", curriculum=CURRICULUM, done=done, total=total)


@app.route("/languages/<subject_id>")
@login_required
def levels(subject_id):
    subject = CURRICULUM.get(subject_id)
    if not subject:
        abort(404)
    rows = get_db().execute(
        "SELECT level, COUNT(*) AS n FROM progress WHERE user_id = ? AND subject = ? GROUP BY level",
        (g.user["id"], subject_id)).fetchall()
    done = {r["level"]: r["n"] for r in rows}
    return render_template("levels.html", subject=subject, subject_id=subject_id, levels=subject["levels"], done=done)


@app.route("/languages/<subject_id>/<level_id>")
@login_required
def lessons(subject_id, level_id):
    subject, level = get_level(subject_id, level_id)
    db = get_db()
    done = {r["lesson"] for r in db.execute(
        "SELECT lesson FROM progress WHERE user_id = ? AND subject = ? AND level = ?",
        (g.user["id"], subject_id, level_id))}
    best = {r["lesson"]: (r["best"], r["total"]) for r in db.execute(
        "SELECT lesson, best, total FROM quiz_results WHERE user_id = ? AND subject = ? AND level = ?",
        (g.user["id"], subject_id, level_id))}
    return render_template("lessons.html", subject=subject, subject_id=subject_id, level=level,
                           level_id=level_id, lessons=level["lessons"], video=level["video"],
                           done=done, best=best)


@app.route("/languages/<subject_id>/<level_id>/<int:num>")
@login_required
def lesson(subject_id, level_id, num):
    subject, level = get_level(subject_id, level_id)
    les = get_lesson(level, num)
    db = get_db()
    row = db.execute(
        "SELECT best, total FROM quiz_results WHERE user_id = ? AND subject = ? AND level = ? AND lesson = ?",
        (g.user["id"], subject_id, level_id, num)).fetchone()
    total = quiz_size(les)
    return render_template("lesson.html", subject=subject, subject_id=subject_id, level=level, level_id=level_id,
                           lesson=les, best=row, qsize=total, pass_mark=pass_mark(total),
                           max_coins=total * COINS_PER_CORRECT,
                           prev_num=num - 1 if num > 1 else None,
                           next_num=num + 1 if num < len(level["lessons"]) else None)


@app.route("/languages/<subject_id>/<level_id>/<int:num>/test", methods=["GET", "POST"])
@login_required
def lesson_test(subject_id, level_id, num):
    subject, level = get_level(subject_id, level_id)
    les = get_lesson(level, num)
    key = f"{subject_id}:{level_id}:{num}"
    total = quiz_size(les)
    ctx = dict(subject=subject, subject_id=subject_id, level=level, level_id=level_id, lesson=les,
               pass_mark=pass_mark(total), next_num=num + 1 if num < len(level["lessons"]) else None)

    if request.method == "POST":
        quiz = session.pop("quiz", None)
        if not quiz or quiz.get("key") != key or len(quiz["ans"]) != total:
            flash("Тест устарел. Начните его заново.")
            return redirect(url_for("lesson_test", subject_id=subject_id, level_id=level_id, num=num))
        review, score = [], 0
        for i, correct in enumerate(quiz["ans"]):
            try:
                chosen = int(request.form.get(f"q{i}", -1))
            except ValueError:
                chosen = -1
            ok = chosen == correct
            score += ok
            review.append({"q": request.form.get(f"t{i}", "")[:300],
                           "options": [o[:200] for o in request.form.getlist(f"o{i}")[:6]],
                           "chosen": chosen, "correct": correct, "ok": ok})
        res = record_result(get_db(), g.user, subject_id, level_id, num, score, total)
        passed, coins, xp = res["passed"], res["coins"], res["xp"]
        return render_template("test.html", mode="result", review=review, score=score, total=total,
                               passed=passed, gained_coins=coins, gained_xp=xp, **ctx)

    questions = build_quiz(level, les)
    session["quiz"] = {"key": key, "ans": [q["correct"] for q in questions]}
    return render_template("test.html", mode="form", questions=questions, **ctx)

# ---------------------------------------------------------------- PLAYER (урок как в Duolingo)

SPEAK_LANG = {"cn": "zh-CN", "en": "en-US", "es": "es-ES", "it": "it-IT", "fr": "fr-FR"}


def build_play_steps(level, lesson, questions):
    words = lesson.get("words") or []
    kind = lesson.get("kind")
    steps = []
    if kind in ("grammar", "intro") or kind == "lesson":
        steps.append({"t": "text", "title": lesson["title"], "text": lesson["text"],
                      "examples": [{"h": w["h"], "p": w["p"], "r": w["r"]} for w in words][:6]})
    elif kind == "words":
        steps += [{"t": "learn", "h": w["h"], "p": w["p"], "r": w["r"]} for w in words[:8]]
    if kind in ("words", "review", "final") and len(words) >= 3:
        pairs = [[w["h"], w["r"]] for w in words[:5]]
        steps.append({"t": "match", "pairs": pairs})
    steps += [{"t": "q", "i": i, "q": q["q"], "options": q["options"]} for i, q in enumerate(questions)]
    if level.get("lang") == "cn":      # китайский: в конце переписываем слова
        steps += [{"t": "write", "h": w["h"], "p": w["p"], "r": w["r"]} for w in words if len(w["h"]) <= 6][:8]
    return steps


@app.route("/languages/<subject_id>/<level_id>/<int:num>/play")
@login_required
def lesson_play(subject_id, level_id, num):
    subject, level = get_level(subject_id, level_id)
    les = get_lesson(level, num)
    questions = build_quiz(level, les)
    session["quiz"] = {"key": f"{subject_id}:{level_id}:{num}", "ans": [q["correct"] for q in questions],
                       "got": [None] * len(questions)}
    nxt = num + 1 if num < len(level["lessons"]) else None
    data = {
        "steps": build_play_steps(level, les, questions),
        "title": les["title"], "total": len(questions), "pass_mark": pass_mark(len(questions)),
        "speak": SPEAK_LANG.get(level.get("lang"), ""), "coins_per": COINS_PER_CORRECT,
        "urls": {
            "answer": url_for("lesson_answer", subject_id=subject_id, level_id=level_id, num=num),
            "finish": url_for("lesson_finish", subject_id=subject_id, level_id=level_id, num=num),
            "again": url_for("lesson_play", subject_id=subject_id, level_id=level_id, num=num),
            "next": url_for("lesson_play", subject_id=subject_id, level_id=level_id, num=nxt) if nxt else None,
            "back": url_for("lessons", subject_id=subject_id, level_id=level_id),
        },
    }
    return render_template("play.html", data=data, lesson=les, level=level)


@app.route("/languages/<subject_id>/<level_id>/<int:num>/answer", methods=["POST"])
@login_required
def lesson_answer(subject_id, level_id, num):
    quiz = session.get("quiz")
    data = request.get_json(silent=True) or {}
    try:
        i, choice = int(data.get("i")), int(data.get("choice"))
    except (TypeError, ValueError):
        return jsonify(error="bad"), 400
    if not quiz or quiz["key"] != f"{subject_id}:{level_id}:{num}" or not 0 <= i < len(quiz["ans"]):
        return jsonify(error="expired"), 400
    if quiz["got"][i] is None:           # засчитывается только первый ответ: подобрать нельзя
        quiz["got"][i] = choice == quiz["ans"][i]
        session["quiz"] = quiz
    return jsonify(ok=bool(quiz["got"][i]), right=quiz["ans"][i])


@app.route("/languages/<subject_id>/<level_id>/<int:num>/finish", methods=["POST"])
@login_required
def lesson_finish(subject_id, level_id, num):
    quiz = session.pop("quiz", None)
    if not quiz or quiz["key"] != f"{subject_id}:{level_id}:{num}":
        return jsonify(error="expired"), 400
    score = sum(1 for x in quiz["got"] if x)
    return jsonify(record_result(get_db(), g.user, subject_id, level_id, num, score, len(quiz["ans"])))

# ---------------------------------------------------------------- ONBOARDING (после регистрации)

@app.route("/hello")
@login_required
def onboarding():
    if not session.get("onboarding"):
        return redirect(url_for("languages"))
    return render_template("onboarding.html")


@app.route("/hello/done")
@login_required
def onboarding_done():
    session.pop("onboarding", None)
    return redirect(url_for("languages"))

# ---------------------------------------------------------------- MARKET (первичная продажа)

@app.route("/market")
@login_required
def market():
    db = get_db()
    cards = db.execute("SELECT * FROM nft_cards ORDER BY price DESC, name").fetchall()
    mine = {r["card_id"]: r["n"] for r in db.execute(
        "SELECT card_id, COUNT(*) AS n FROM nft_owned WHERE owner_id = ? GROUP BY card_id", (g.user["id"],))}
    floors = {r["card_id"]: r["p"] for r in db.execute("SELECT card_id, MIN(price) AS p FROM listings GROUP BY card_id")}
    owners = {r["card_id"]: r["n"] for r in db.execute(
        "SELECT card_id, COUNT(DISTINCT owner_id) AS n FROM nft_owned GROUP BY card_id")}
    counts = {"all": len(cards), "stock": sum(1 for c in cards if c["minted"] < c["supply"]),
              "sold": sum(1 for c in cards if c["minted"] >= c["supply"])}
    f = request.args.get("f", "all")
    if f == "stock":
        cards = [c for c in cards if c["minted"] < c["supply"]]
    elif f == "sold":
        cards = [c for c in cards if c["minted"] >= c["supply"]]
    else:
        f = "all"
    return render_template("market.html", cards=cards, mine=mine, floors=floors, owners=owners, counts=counts, f=f)


@app.route("/buy/<card_id>", methods=["POST"])
@login_required
def buy(card_id):
    db = get_db()
    card = db.execute("SELECT * FROM nft_cards WHERE id = ?", (card_id,)).fetchone()
    if not card:
        abort(404)
    if card["minted"] >= card["supply"]:
        flash("Тираж распродан. Ищите эту карточку на бирже.")
        return redirect(url_for("exchange", card=card_id))
    if not charge(db, g.user, card["price"]):
        db.rollback()
        flash("Недостаточно токенов.")
        return redirect(url_for("market"))
    cur = db.execute("UPDATE nft_cards SET minted = minted + 1 WHERE id = ? AND minted = ?", (card_id, card["minted"]))
    if cur.rowcount != 1:
        db.rollback()
        flash("Не удалось купить, попробуйте ещё раз.")
        return redirect(url_for("market"))
    serial = card["minted"] + 1
    db.execute("INSERT INTO nft_owned (card_id, serial, owner_id) VALUES (?,?,?)", (card_id, serial, g.user["id"]))
    db.execute("INSERT INTO trades (card_id, serial, seller_id, buyer_id, price) VALUES (?,?,NULL,?,?)",
               (card_id, serial, g.user["id"], card["price"]))
    db.commit()
    flash(f"Куплено: {card['name']} #{serial} из {card['supply']}")
    return redirect(url_for("collection"))

# ---------------------------------------------------------------- EXCHANGE (биржа, вторичный рынок)

@app.route("/exchange")
@login_required
def exchange():
    db = get_db()
    card = request.args.get("card", "")
    sort = request.args.get("sort", "new")
    order = {"cheap": "l.price ASC", "expensive": "l.price DESC"}.get(sort, "l.id DESC")
    where, args = ("WHERE l.card_id = ?", [card]) if card else ("", [])
    lots = db.execute(
        f"""SELECT l.id, l.card_id, l.serial, l.price, l.seller_id, u.username AS seller,
                   c.name, c.icon, c.image, c.rarity, c.supply
            FROM listings l JOIN nft_cards c ON c.id = l.card_id JOIN users u ON u.id = l.seller_id
            {where} ORDER BY {order}""", args).fetchall()
    trades = db.execute(
        """SELECT t.price, t.serial, c.name, c.icon, s.username AS seller, b.username AS buyer, t.created
           FROM trades t JOIN nft_cards c ON c.id = t.card_id
           LEFT JOIN users s ON s.id = t.seller_id LEFT JOIN users b ON b.id = t.buyer_id
           WHERE t.seller_id IS NOT NULL ORDER BY t.id DESC LIMIT 10""").fetchall()
    cards = db.execute("SELECT id, name FROM nft_cards ORDER BY name").fetchall()
    return render_template("exchange.html", lots=lots, trades=trades, cards=cards, card=card, sort=sort)


@app.route("/exchange/buy/<int:listing_id>", methods=["POST"])
@login_required
def exchange_buy(listing_id):
    db = get_db()
    lot = db.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
    if not lot:
        flash("Лот уже продан или снят с продажи.")
        return redirect(url_for("exchange"))
    if lot["seller_id"] == g.user["id"]:
        flash("Нельзя купить свою же карточку.")
        return redirect(url_for("exchange"))
    if not charge(db, g.user, lot["price"]):
        db.rollback()
        flash("Недостаточно токенов.")
        return redirect(url_for("exchange"))
    db.execute("DELETE FROM listings WHERE id = ?", (listing_id,))
    cur = db.execute("UPDATE nft_owned SET owner_id = ? WHERE card_id = ? AND serial = ? AND owner_id = ?",
                     (g.user["id"], lot["card_id"], lot["serial"], lot["seller_id"]))
    if cur.rowcount != 1:
        db.rollback()
        flash("Сделка не удалась: карточка сменила владельца.")
        return redirect(url_for("exchange"))
    fee = lot["price"] * FEE_PERCENT // 100
    db.execute("UPDATE users SET coins = coins + ? WHERE id = ?", (lot["price"] - fee, lot["seller_id"]))
    db.execute("INSERT INTO trades (card_id, serial, seller_id, buyer_id, price) VALUES (?,?,?,?,?)",
               (lot["card_id"], lot["serial"], lot["seller_id"], g.user["id"], lot["price"]))
    db.commit()
    flash(f"Сделка завершена: карточка #{lot['serial']} теперь в вашей коллекции.")
    return redirect(url_for("collection"))


@app.route("/exchange/cancel/<int:listing_id>", methods=["POST"])
@login_required
def exchange_cancel(listing_id):
    db = get_db()
    cur = db.execute("DELETE FROM listings WHERE id = ? AND seller_id = ?", (listing_id, g.user["id"]))
    db.commit()
    flash("Лот снят с продажи." if cur.rowcount else "Лот не найден.")
    return redirect(url_for("collection"))


@app.route("/collection")
@login_required
def collection():
    rows = get_db().execute(
        """SELECT o.card_id, o.serial, c.name, c.icon, c.image, c.rarity, c.supply, c.price,
                  l.id AS listing_id, l.price AS listing_price
           FROM nft_owned o JOIN nft_cards c ON c.id = o.card_id
           LEFT JOIN listings l ON l.card_id = o.card_id AND l.serial = o.serial
           WHERE o.owner_id = ? ORDER BY c.price DESC, o.card_id, o.serial""", (g.user["id"],)).fetchall()
    return render_template("collection.html", items=rows)


@app.route("/collection/list/<card_id>/<int:serial>", methods=["POST"])
@login_required
def list_card(card_id, serial):
    db = get_db()
    own = db.execute("SELECT 1 FROM nft_owned WHERE card_id = ? AND serial = ? AND owner_id = ?",
                     (card_id, serial, g.user["id"])).fetchone()
    if not own:
        abort(404)
    try:
        price = int(request.form.get("price", ""))
    except ValueError:
        price = 0
    if not 1 <= price <= 1_000_000:
        flash("Цена должна быть целым числом от 1 до 1 000 000.")
        return redirect(url_for("collection"))
    try:
        db.execute("INSERT INTO listings (card_id, serial, seller_id, price) VALUES (?,?,?,?)",
                   (card_id, serial, g.user["id"], price))
        db.commit()
        flash(f"Карточка #{serial} выставлена на биржу за {price} токенов.")
    except dbc.IntegrityError:
        db.rollback()
        flash("Эта карточка уже выставлена на биржу.")
    return redirect(url_for("collection"))

# ---------------------------------------------------------------- BACKGROUNDS

@app.route("/backgrounds")
@login_required
def backgrounds():
    return render_template("backgrounds.html", themes=THEMES, current_theme=g.user["theme"])


@app.route("/backgrounds/<theme_key>", methods=["POST"])
@login_required
def set_background(theme_key):
    if theme_key not in THEMES:
        abort(404)
    db = get_db()
    db.execute("UPDATE users SET theme = ? WHERE id = ?", (theme_key, g.user["id"]))
    db.commit()
    return redirect(url_for("backgrounds"))

# ---------------------------------------------------------------- FRIENDS

@app.route("/friends")
@login_required
def friends():
    db = get_db()
    friend_list = db.execute(
        """SELECT u.id, u.username, u.xp FROM friends f JOIN users u ON u.id = f.friend_id
           WHERE f.user_id = ? ORDER BY u.username""", (g.user["id"],)).fetchall()
    query = request.args.get("q", "").strip()
    results = []
    if query:
        results = db.execute(
            """SELECT id, username, xp FROM users
               WHERE username LIKE ? AND id != ?
                 AND id NOT IN (SELECT friend_id FROM friends WHERE user_id = ?) LIMIT 20""",
            (f"%{query}%", g.user["id"], g.user["id"])).fetchall()
    return render_template("friends.html", friends=friend_list, results=results, query=query)


@app.route("/friends/add/<int:friend_id>", methods=["POST"])
@login_required
def add_friend(friend_id):
    db = get_db()
    if friend_id == g.user["id"] or not db.execute("SELECT 1 FROM users WHERE id = ?", (friend_id,)).fetchone():
        abort(404)
    db.execute("INSERT OR IGNORE INTO friends (user_id, friend_id) VALUES (?, ?)", (g.user["id"], friend_id))
    db.execute("INSERT OR IGNORE INTO friends (user_id, friend_id) VALUES (?, ?)", (friend_id, g.user["id"]))
    db.commit()
    flash("Друг добавлен!")
    return redirect(url_for("friends"))


@app.route("/friends/remove/<int:friend_id>", methods=["POST"])
@login_required
def remove_friend(friend_id):
    db = get_db()
    db.execute("DELETE FROM friends WHERE (user_id = ? AND friend_id = ?) OR (user_id = ? AND friend_id = ?)",
               (g.user["id"], friend_id, friend_id, g.user["id"]))
    db.commit()
    return redirect(url_for("friends"))

# ---------------------------------------------------------------- MESSAGES

@app.route("/messages", defaults={"friend_id": None}, methods=["GET", "POST"])
@app.route("/messages/<int:friend_id>", methods=["GET", "POST"])
@login_required
def messages(friend_id):
    db = get_db()
    me = g.user["id"]
    if friend_id == me:
        abort(404)
    partners = db.execute(
        """SELECT * FROM (
             SELECT u.id, u.username, u.avatar,
                    (SELECT MAX(m.id) FROM messages m
                      WHERE (m.sender_id = u.id AND m.receiver_id = :me) OR (m.sender_id = :me AND m.receiver_id = u.id)) AS last_id,
                    (SELECT COUNT(*) FROM messages m
                      WHERE m.sender_id = u.id AND m.receiver_id = :me AND m.is_read = 0) AS unread
             FROM users u
             WHERE u.id != :me AND (u.id IN (SELECT friend_id FROM friends WHERE user_id = :me)
                   OR u.id IN (SELECT sender_id FROM messages WHERE receiver_id = :me)
                   OR u.id IN (SELECT receiver_id FROM messages WHERE sender_id = :me))
           ) t ORDER BY (last_id IS NULL), last_id DESC, username""", {"me": me}).fetchall()
    active, chat = None, []
    if friend_id is not None:
        active = db.execute("SELECT id, username, avatar FROM users WHERE id = ?", (friend_id,)).fetchone()
        if active is None:
            abort(404)
        if request.method == "POST":
            body = request.form.get("body", "").strip()
            if body:
                db.execute("INSERT INTO messages (sender_id, receiver_id, body) VALUES (?, ?, ?)",
                           (me, friend_id, body[:1000]))
                db.commit()
            return redirect(url_for("messages", friend_id=friend_id))
        db.execute("UPDATE messages SET is_read = 1 WHERE sender_id = ? AND receiver_id = ? AND is_read = 0",
                   (friend_id, me))
        db.commit()
        chat = db.execute(
            """SELECT * FROM messages
               WHERE (sender_id = ? AND receiver_id = ?) OR (sender_id = ? AND receiver_id = ?)
               ORDER BY id""", (me, friend_id, friend_id, me)).fetchall()
    return render_template("messages.html", partners=partners, active_friend=active, chat=chat)


@app.route("/messages/new", methods=["POST"])
@login_required
def new_chat():
    name = request.form.get("username", "").strip()
    row = get_db().execute("SELECT id FROM users WHERE username = ? COLLATE NOCASE", (name,)).fetchone()
    if not row or row["id"] == g.user["id"]:
        flash("Пользователь не найден.")
        return redirect(url_for("messages"))
    return redirect(url_for("messages", friend_id=row["id"]))

# ---------------------------------------------------------------- NEWS

@app.route("/news", methods=["GET", "POST"])
@login_required
def news():
    db = get_db()
    if request.method == "POST":
        if not g.user["is_admin"]:
            abort(403)
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        if title and content:
            db.execute("INSERT INTO news (title, content, author_id) VALUES (?, ?, ?)",
                       (title[:120], content[:2000], g.user["id"]))
            db.commit()
            flash("Новость опубликована!")
        return redirect(url_for("news"))
    posts = db.execute(
        """SELECT n.id, n.title, n.content, n.created, u.username AS author
           FROM news n JOIN users u ON u.id = n.author_id ORDER BY n.id DESC""").fetchall()
    return render_template("news.html", posts=posts)


@app.route("/news/<int:news_id>/delete", methods=["POST"])
@admin_required
def delete_news(news_id):
    db = get_db()
    db.execute("DELETE FROM news WHERE id = ?", (news_id,))
    db.commit()
    return redirect(url_for("news"))

# ---------------------------------------------------------------- ADMIN

@app.route("/admin")
@admin_required
def admin():
    db = get_db()
    stats = {
        "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "lessons": db.execute("SELECT COUNT(*) FROM progress").fetchone()[0],
        "messages": db.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
        "trades": db.execute("SELECT COUNT(*) FROM trades").fetchone()[0],
        "news": db.execute("SELECT COUNT(*) FROM news").fetchone()[0],
    }
    users = db.execute(
        """SELECT u.id, u.username, u.xp, u.coins, u.is_admin,
                  (SELECT COUNT(*) FROM progress p WHERE p.user_id = u.id) AS lessons
           FROM users u ORDER BY u.id""").fetchall()
    return render_template("admin.html", stats=stats, users=users)


@app.route("/admin/user/<int:uid>/reward", methods=["POST"])
@admin_required
def admin_reward(uid):
    try:
        xp = max(-100000, min(100000, int(request.form.get("xp") or 0)))
        coins = max(-100000, min(100000, int(request.form.get("coins") or 0)))
    except ValueError:
        flash("Введите целые числа.")
        return redirect(url_for("admin"))
    db = get_db()
    cur = db.execute("UPDATE users SET xp = MAX(0, xp + ?), coins = MAX(0, coins + ?) WHERE id = ?", (xp, coins, uid))
    db.commit()
    flash("Начисление выполнено." if cur.rowcount else "Пользователь не найден.")
    return redirect(url_for("admin"))


@app.route("/admin/user/<int:uid>/toggle_admin", methods=["POST"])
@owner_required
def admin_toggle(uid):
    if uid == g.user["id"]:
        flash("Нельзя менять права самому себе.")
        return redirect(url_for("admin"))
    db = get_db()
    db.execute("UPDATE users SET is_admin = 1 - is_admin WHERE id = ?", (uid,))
    db.commit()
    flash("Права обновлены.")
    return redirect(url_for("admin"))


@app.route("/admin/user/<int:uid>/delete", methods=["POST"])
@admin_required
def admin_delete(uid):
    if uid == g.user["id"]:
        flash("Нельзя удалить самого себя.")
        return redirect(url_for("admin"))
    db = get_db()
    target = db.execute("SELECT username, is_admin FROM users WHERE id = ?", (uid,)).fetchone()
    if target is None:
        abort(404)
    if target["username"] == OWNER_USERNAME:
        abort(403)
    if target["is_admin"] and not is_owner(g.user):
        flash("Удалять администраторов может только владелец.")
        return redirect(url_for("admin"))
    db.execute("DELETE FROM users WHERE id = ?", (uid,))
    db.commit()
    flash("Пользователь удалён.")
    return redirect(url_for("admin"))


def read_nft_image(file):
    """Проверяет загруженную картинку NFT. Возвращает (mime, bytes) или (\"\", None), если файла нет."""
    if not file or not file.filename:
        return "", None
    data = file.read(1_500_001)
    if len(data) > 1_500_000:
        raise ValueError("Картинка больше 1,5 МБ.")
    if data.startswith(b"\x89PNG"):
        return "image/png", data
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", data
    if data.startswith(b"GIF8"):
        return "image/gif", data
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", data
    raise ValueError("Нужна картинка PNG, JPG, GIF или WEBP.")


@app.route("/nft-img/<card_id>")
def nft_image(card_id):
    row = get_db().execute("SELECT mime, data FROM nft_images WHERE card_id = ?", (card_id,)).fetchone()
    if row is None:
        abort(404)
    resp = Response(bytes(row["data"]), mimetype=row["mime"])
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@app.route("/admin/nft", methods=["GET", "POST"])
@admin_required
def admin_nft():
    db = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()[:60]
        icon = request.form.get("icon", "").strip()[:8] or "🖼"
        descr = request.form.get("descr", "").strip()[:200]
        rarity = request.form.get("rarity", "")
        try:
            price = int(request.form.get("price", ""))
            supply = int(request.form.get("supply", ""))
        except ValueError:
            price = supply = 0
        if not name or rarity not in RARITIES or not 1 <= price <= 1_000_000 or not 1 <= supply <= 10_000:
            flash("Проверьте поля: название, редкость, цена (1–1 000 000) и тираж (1–10 000).")
            return redirect(url_for("admin_nft"))
        card_id = "nft_" + secrets.token_hex(4)
        try:
            mime, data = read_nft_image(request.files.get("image"))
        except ValueError as exc:
            flash(str(exc))
            return redirect(url_for("admin_nft"))
        db.execute("INSERT INTO nft_cards (id, name, rarity, price, icon, descr, supply, image) VALUES (?,?,?,?,?,?,?,?)",
                   (card_id, name, rarity, price, icon, descr, supply, mime))
        if data:
            db.execute("INSERT INTO nft_images (card_id, mime, data) VALUES (?, ?, ?)", (card_id, mime, data))
        db.commit()
        flash(f"Карточка «{name}» создана. Тираж: {supply}.")
        return redirect(url_for("admin_nft"))
    cards = db.execute("SELECT * FROM nft_cards ORDER BY created DESC, name").fetchall()
    return render_template("admin_nft.html", cards=cards, rarities=list(RARITIES))


@app.route("/admin/nft/<card_id>/delete", methods=["POST"])
@admin_required
def admin_nft_delete(card_id):
    db = get_db()
    card = db.execute("SELECT minted FROM nft_cards WHERE id = ?", (card_id,)).fetchone()
    if card is None:
        abort(404)
    if card["minted"] > 0:
        flash("Нельзя удалить карточку, которую уже купили.")
    else:
        db.execute("DELETE FROM nft_images WHERE card_id = ?", (card_id,))
        db.execute("DELETE FROM nft_cards WHERE id = ?", (card_id,))
        db.commit()
        flash("Карточка удалена.")
    return redirect(url_for("admin_nft"))


@app.route("/admin/nft/<card_id>/supply", methods=["POST"])
@admin_required
def admin_nft_supply(card_id):
    try:
        extra = int(request.form.get("extra", ""))
    except ValueError:
        extra = 0
    db = get_db()
    if not 1 <= extra <= 10_000:
        flash("Введите число от 1 до 10 000.")
    else:
        cur = db.execute("UPDATE nft_cards SET supply = supply + ? WHERE id = ?", (extra, card_id))
        db.commit()
        flash("Тираж увеличен." if cur.rowcount else "Карточка не найдена.")
    return redirect(url_for("admin_nft"))

# ---------------------------------------------------------------- ADMIN: выдача токенов

@app.route("/admin/grant", methods=["POST"])
@admin_required
def admin_grant():
    name = request.form.get("username", "").strip()
    try:
        amount = int(request.form.get("amount", ""))
    except ValueError:
        amount = 0
    if amount == 0 or abs(amount) > 1_000_000:
        flash("Введите целое число токенов (от −1 000 000 до 1 000 000, не ноль).")
        return redirect(url_for("admin"))
    db = get_db()
    row = db.execute("SELECT id, username FROM users WHERE username = ? COLLATE NOCASE", (name,)).fetchone()
    if row is None:
        flash("Пользователь не найден.")
        return redirect(url_for("admin"))
    db.execute("UPDATE users SET coins = MAX(0, coins + ?) WHERE id = ?", (amount, row["id"]))
    db.commit()
    flash(f"{amount:+d} токенов → {row['username']}")
    return redirect(url_for("admin"))

# ---------------------------------------------------------------- PROFILE / LEADERBOARD

def user_stats(db, user):
    uid = user["id"]
    lessons = db.execute("SELECT COUNT(*) FROM progress WHERE user_id = ?", (uid,)).fetchone()[0]
    correct, asked = db.execute("SELECT COALESCE(SUM(best), 0), COALESCE(SUM(total), 0) FROM quiz_results WHERE user_id = ?",
                                (uid,)).fetchone()
    cards, value = db.execute(
        "SELECT COUNT(*), COALESCE(SUM(c.price), 0) FROM nft_owned o JOIN nft_cards c ON c.id = o.card_id WHERE o.owner_id = ?",
        (uid,)).fetchone()
    rank = None if user["is_admin"] else db.execute("SELECT COUNT(*) + 1 FROM users WHERE xp > ? AND is_admin = 0", (user["xp"],)).fetchone()[0]
    return {"lessons": lessons, "correct": correct, "asked": asked, "cards": cards, "value": value, "rank": rank,
            "level": user["xp"] // 100 + 1, "to_next": 100 - user["xp"] % 100}


@app.route("/profile", defaults={"username": None})
@app.route("/profile/<username>")
@login_required
def profile(username):
    db = get_db()
    target = g.user if username is None else db.execute(
        "SELECT * FROM users WHERE username = ? COLLATE NOCASE", (username,)).fetchone()
    if target is None:
        abort(404)
    cards = db.execute(
        """SELECT o.card_id, o.serial, c.name, c.icon, c.image, c.rarity, c.supply
           FROM nft_owned o JOIN nft_cards c ON c.id = o.card_id
           WHERE o.owner_id = ? ORDER BY c.price DESC, o.serial LIMIT 12""", (target["id"],)).fetchall()
    return render_template("profile.html", target=target, stats=user_stats(db, target), cards=cards,
                           mine=target["id"] == g.user["id"], avatars=AVATARS, grades=GRADES, ui_styles=UI_STYLES)


@app.route("/me/edit", methods=["POST"])
@login_required
def profile_edit():
    avatar = request.form.get("avatar", "")
    bio = request.form.get("bio", "").strip()[:200]
    full_name = request.form.get("full_name", "").strip()[:40]
    grade = request.form.get("grade", "")
    db = get_db()
    db.execute("UPDATE users SET avatar = ?, bio = ?, full_name = ?, grade = ? WHERE id = ?",
               (avatar if avatar in AVATARS else g.user["avatar"], bio, full_name,
                grade if grade in GRADES else "", g.user["id"]))
    db.commit()
    flash("Профиль сохранён.")
    return redirect(url_for("profile"))


@app.route("/me/password", methods=["POST"])
@login_required
def profile_password():
    old, new = request.form.get("old", ""), request.form.get("new", "")
    if not check_password_hash(g.user["password_hash"], old):
        flash("Старый пароль указан неверно.")
    elif len(new) < 6:
        flash("Новый пароль должен быть не короче 6 символов.")
    else:
        db = get_db()
        db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(new), g.user["id"]))
        db.commit()
        flash("Пароль изменён.")
    return redirect(url_for("profile"))


@app.route("/style/<key>", methods=["POST"])
@login_required
def set_style(key):
    if key not in UI_STYLES:
        abort(404)
    theme = g.user["theme"]
    if key == "inno":
        theme = "white"
    elif THEMES.get(theme, {}).get("light"):
        theme = DEFAULT_THEME
    db = get_db()
    db.execute("UPDATE users SET style = ?, theme = ? WHERE id = ?", (key, theme, g.user["id"]))
    db.commit()
    return redirect(url_for("backgrounds" if request.form.get("next") == "backgrounds" else "profile"))


LEADERBOARDS = {
    "xp": ("⭐ Опыт", "SELECT u.id, u.username, u.avatar, u.is_admin, u.xp AS score FROM users u WHERE u.is_admin = 0 ORDER BY u.xp DESC, u.username LIMIT 50"),
    "lessons": ("📚 Уроки", """SELECT u.id, u.username, u.avatar, u.is_admin, COUNT(p.lesson) AS score
                               FROM users u LEFT JOIN progress p ON p.user_id = u.id
                               WHERE u.is_admin = 0 GROUP BY u.id ORDER BY score DESC, u.username LIMIT 50"""),
    "nft": ("💎 NFT", """SELECT u.id, u.username, u.avatar, u.is_admin, COUNT(o.serial) AS score
                         FROM users u LEFT JOIN nft_owned o ON o.owner_id = u.id
                         WHERE u.is_admin = 0 GROUP BY u.id ORDER BY score DESC, u.username LIMIT 50"""),
    "tokens": ("🪙 Токены", "SELECT u.id, u.username, u.avatar, u.is_admin, u.coins AS score FROM users u WHERE u.is_admin = 0 ORDER BY u.coins DESC, u.username LIMIT 50"),
}


@app.route("/leaderboard")
@login_required
def leaderboard():
    by = request.args.get("by", "xp")
    if by not in LEADERBOARDS:
        by = "xp"
    rows = get_db().execute(LEADERBOARDS[by][1]).fetchall()
    return render_template("leaderboard.html", rows=rows, by=by, boards={k: v[0] for k, v in LEADERBOARDS.items()})

# ---------------------------------------------------------------- RUN

init_db()

if __name__ == "__main__":
    app.run(port=5001, debug=False)
