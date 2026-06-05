#!/data/data/com.termux/files/usr/bin/sh
cd "$(dirname "$0")"
termux-wake-lock
nohup python3 start.py > rubika_bot.log 2>&1 &
echo "ربات روبیکا در پس‌زمینه اجرا شد. مرورگر را باز کن و برو به http://127.0.0.1:5000"
