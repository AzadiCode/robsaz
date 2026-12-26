# Bot Studio — AI GUIDE (هر دور اول این را بخوان)

ربات‌ساز بصری (Mini App). Python + Flask + MongoDB، وب‌هوک روی Render. فایل‌ها فلت، بدون پوشه، با import صریح.

**FAST START:** راهنما را بخوان → Quick routing → فقط همان فایل‌ها → پیاده کن → تست و تحویل.

## Working rules
1. فقط فایل‌های لازم را باز کن.
2. بعد از تغییر: `python3 -m py_compile *.py` و `python3 test_all.py`.
3. تحویل: `studio-changed.zip` فقط با فایل‌های تغییرکرده + این راهنما، همراه فهرست فایل‌ها.
4. File map و Changelog را به‌روز کن. گزینه‌ی بی‌عملکرد نساز.

## File map / Quick routing
| فایل | کار |
|---|---|
| app.py | مسیرها، احراز هویت، وب‌هوک |
| config.py | env |
| db.py, memory_db.py | Mongo یا دیتابیس موقت، رمز توکن |
| tg.py | Bot API |
| registry.py, node_executors.py | بلوک تازه (+ برچسب فیلد در index.html) |
| engine.py, validate.py | منطق و اعتبارسنجی |
| runtime.py | صف و رفتار ربات ساخته‌شده |
| publish.py | انتشار و rollback |
| index.html | رابط استودیو |
| test_all.py | تست |

## راه‌اندازی روی Render
1. توکن ربات استودیو را از BotFather بگیرید و در MongoDB Atlas یک Cluster بسازید.
2. فایل‌ها را در GitHub بگذارید و Web Service (Python) بسازید.
3. Build: `pip install -r requirements.txt` ، Start: `gunicorn app:app --workers 1 --threads 8`
4. Environment: BOT_TOKEN، SECRET_KEY، MONGO_URI (BASE_URL خودکار است).

اجرای محلی: `DEV_MODE=1 SECRET_KEY=local flask --app "app:create_app()" run` (روی سرور DEV_MODE نگذارید).
بدون MONGO_URI داده‌ها با ری‌استارت پاک می‌شوند.

**تست نشده:** تلگرام واقعی، MongoDB واقعی، gunicorn، Render، مرورگر.

## Changelog
- 0.3: مهاجرت به Flask + MongoDB و ساختار نمونه
- 0.4: رابط موبایل جدید (بوم، کتابخانه، تنظیمات به شکل Bottom Sheet)
- 0.5: بلوک‌های عضو جدید، ویدیو/فایل/صدا/موقعیت، ویرایش/حذف/سنجاق، مدیر، کیبورد، چندراهی، توقف، محاسبه، مقایسه عددی
- 0.6: data.py، بلوک‌های رکورد و Data Studio
- 0.7: اتصال با کشیدن، ذخیرهٔ غیرمسدودکننده، رابط فشرده، مرتب‌سازی، Pinch zoom
- 0.8: ai.py (Copilot با تأیید)، بلوک HTTP
- 0.9: مکث، حلقه، زیرگردش‌کار، AND/OR، فایل/مخاطب، مدیر، همگانی، کپی، تاریخ، قالب‌ها، بررسی خطا
- 1.0: هر دکمه خروجی مستقیم دارد (port = b:متن)، ویرایشگر دکمه، گزارش خطای ربات
