"""Registration, login and password handling (PBKDF2-HMAC-SHA256 from the standard library)."""
import hashlib
import hmac
import re
import secrets

from . import db

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
ITERATIONS = 200_000


class AuthError(Exception):
    """Raised with a message that is safe to show to the user."""


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password, stored):
    try:
        scheme, iterations, salt_hex, digest_hex = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def validate_password(password):
    """Return an error message, or None when the password is acceptable."""
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain at least one letter and one number."
    return None


def register(full_name, email, password, confirm):
    full_name, email = (full_name or "").strip(), (email or "").strip().lower()
    if not 2 <= len(full_name) <= 100:
        raise AuthError("Please enter your full name (2-100 characters).")
    if not EMAIL_RE.match(email) or len(email) > 120:
        raise AuthError("Please enter a valid email address.")
    problem = validate_password(password or "")
    if problem:
        raise AuthError(problem)
    if password != confirm:
        raise AuthError("Passwords do not match.")
    if db.query_one("SELECT id FROM users WHERE email = ?", (email,)):
        raise AuthError("An account with this email already exists.")
    return db.execute("INSERT INTO users (full_name, email, password_hash) VALUES (?, ?, ?)",
                      (full_name, email, hash_password(password)))


def login(email, password):
    """Return the user dict (without the password hash) or raise AuthError."""
    user = db.query_one("SELECT * FROM users WHERE email = ?", ((email or "").strip().lower(),))
    # same message for unknown email and wrong password
    if user is None or not verify_password(password or "", user["password_hash"]):
        raise AuthError("Invalid email or password.")
    return {"id": user["id"], "full_name": user["full_name"], "email": user["email"]}


def change_password(user_id, old, new, confirm):
    user = db.query_one("SELECT * FROM users WHERE id = ?", (user_id,))
    if user is None or not verify_password(old or "", user["password_hash"]):
        raise AuthError("Current password is incorrect.")
    problem = validate_password(new or "")
    if problem:
        raise AuthError(problem)
    if new != confirm:
        raise AuthError("New passwords do not match.")
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new), user_id))


def check_password(user_id, password):
    user = db.query_one("SELECT password_hash FROM users WHERE id = ?", (user_id,))
    return bool(user) and verify_password(password or "", user["password_hash"])
