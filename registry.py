"""Node contracts: type -> (title, category, output ports, config fields, required)."""
NODES = {
 "command": ("دستور", "شروع", ["next"], ["command"], ["command"]),
 "message": ("دریافت پیام", "شروع", ["next"], [], []),
 "callback": ("کلیک دکمه", "شروع", ["next"], ["data"], ["data"]),
 "send": ("ارسال پیام", "پیام", ["next"], ["text", "buttons"], ["text"]),
 "photo": ("ارسال عکس", "پیام", ["next"], ["url", "text", "buttons"], ["url"]),
 "ask": ("پرسیدن و انتظار", "تعامل", ["next"], ["text", "name", "kind"], ["text", "name"]),
 "if": ("شرط", "منطق", ["true", "false"], ["left", "op", "right"], ["left"]),
 "set": ("تنظیم متغیر", "داده", ["next"], ["name", "value"], ["name"]),
}
TRIGGERS = {"command", "message", "callback"}
