"""تنظیمات محیطی و محدودیت‌ها."""
import os, hashlib, base64

def env(name, default=""):
    return os.environ.get(name, "").strip() or default

BOT_TOKEN = env("BOT_TOKEN")
SECRET_KEY = env("SECRET_KEY")
MONGO_URI = env("MONGO_URI")
DB_NAME = env("DB_NAME", "bot_studio")
BASE_URL = (env("BASE_URL") or env("RENDER_EXTERNAL_URL")).rstrip("/")
DEV_MODE = env("DEV_MODE") == "1"

def require():
    if not BOT_TOKEN or not BASE_URL or len(SECRET_KEY) < 24:
        raise RuntimeError("BOT_TOKEN و BASE_URL و SECRET_KEY (حداقل ۲۴ نویسه) لازم است")

def secret(name):
    return hashlib.sha256((name + SECRET_KEY + BOT_TOKEN).encode()).hexdigest()[:40]

def fernet_key():
    return base64.urlsafe_b64encode(hashlib.sha256(SECRET_KEY.encode()).digest())

AI_BASE_URL = env("AI_BASE_URL")
AI_API_KEY = env("AI_API_KEY")
AI_MODEL = env("AI_MODEL")
