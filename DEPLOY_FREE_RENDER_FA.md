# راه‌اندازی آزمایشی رایگان VENDO روی Render

## آماده‌سازی
1. فایل ZIP را از حالت فشرده خارج کنید.
2. پوشه `backend` را به عنوان ریشه پروژه در GitHub قرار دهید (محتویات داخل backend باید در ریشه repository باشند).
3. در Render وارد New > Blueprint شوید و repository را متصل کنید؛ یا New > Web Service را انتخاب کنید.
4. اگر Web Service را دستی می‌سازید:
   - Runtime: Python
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Instance type: Free
5. پس از Deploy، آدرس `https://YOUR-SERVICE.onrender.com` را باز کنید.

## نکته‌های تست
- این نسخه Frontend و Backend را از یک سرویس ارائه می‌کند.
- برای تست از فایل‌های غیرمهم استفاده کنید؛ فایل‌های آپلودشده در فضای محلی سرویس رایگان پایدار نیستند.
- سرویس رایگان بعد از ۱۵ دقیقه بی‌درخواست به خواب می‌رود.
- قبل از استفاده واقعی، احراز هویت، فضای ذخیره‌سازی دائمی، محدودیت حجم آپلود و پشتیبان‌گیری باید اضافه شود.
