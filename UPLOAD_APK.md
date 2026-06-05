### ساخت خودکار APK با GitHub Actions

1. یک مخزن جدید در GitHub بساز و این پوشه را به آن push کن (یا اگر قبلاً ریپو داری، از آن استفاده کن).

2. دستورات نمونه برای push: (تنظیم remote را با نام `origin` انجام بده)

```bash
git init
git add .
git commit -m "add rubika panel + android wrapper"
git branch -M main
git remote add origin https://github.com/<your-username>/<repo-name>.git
git push -u origin main
```

3. بعد از push، به صفحه Actions در GitHub برو. کار جریان CI با نام `Build Android APK` اجرا خواهد شد.

4. وقتی اجرا تمام شد، وارد صفحه اجرای مربوطه شو و در بخش `Artifacts` فایل `rubika-android-apk` را دانلود کن — داخلش فایل `app-debug.apk` هست.

5. نصب روی گوشی: فایل APK را روی گوشی منتقل کن یا لینک دانلود را باز کرده و نصب را انجام بده (ممکن است نیاز به فعال کردن `Install from unknown sources` باشد).

پیشنهاد: اگر می‌خواهی من پوش را هم برایت انجام بدهم، باید دسترسی GitHub یا یک توکن و آدرس ریپو را به من بدهی (من نمی‌توانم بدون اعتبار از اینجا مستقیم به GitHub push کنم).