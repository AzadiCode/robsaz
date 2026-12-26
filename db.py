"""MongoDB (یا دیتابیس موقت) و رمز توکن."""
from cryptography.fernet import Fernet
import config
from pymongo.errors import DuplicateKeyError

db = None

def init(database=None):
    global db
    if database is None and config.MONGO_URI:
        from pymongo import MongoClient
        database = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=8000)[config.DB_NAME]
    elif database is None:
        import memory_db
        database = memory_db.Database()
    db = database
    db.queue.create_index([("status", 1)])

def encrypt(s):
    return Fernet(config.fernet_key()).encrypt(s.encode()).decode()

def decrypt(s):
    return Fernet(config.fernet_key()).decrypt(s.encode()).decode()
