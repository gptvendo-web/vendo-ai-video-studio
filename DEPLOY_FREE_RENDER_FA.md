# VENDO AI VIDEO STUDIO — MVP v0.5

## Deploy on Render
- Repository root must contain `render.yaml`, `requirements.txt`, and `app/`.
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check: `/api/health`

## Included
- Responsive Persian RTL frontend
- FastAPI project create/list/detail endpoints
- Reference video upload with extension and size checks
- Scene JSON editing and approval workflow
- Sample Sam Coffee menu data endpoint (clearly marked as unverified sample data)
- `/index.html` and `/` both serve the app
- Service worker does not intercept API or upload requests

## Important MVP limitations
- AI video analysis, automated menu scraping, background removal, 3D reconstruction, and actual video rendering are not implemented.
- Free Render services have ephemeral local storage. Uploaded videos and JSON projects may be lost after restart/redeploy. Do not use this as durable client storage.
- The sample menu endpoint uses previously prepared example data and must be verified against the live menu before production use.


## نکته نسخه ۰.۶
این نسخه ارسال فایل را با XMLHttpRequest انجام می‌دهد تا درصد بارگذاری روی موبایل نمایش داده شود و خطاهای قطع ارتباط/پایان زمان انتظار مشخص باشند. همچنین وضعیت اتصال به API در بالای صفحه نمایش داده می‌شود.

برای جایگزینی، محتوای فایل ZIP را در ریشه همان مخزن GitHub بارگذاری و فایل‌های هم‌نام را جایگزین کنید؛ پوشه `app`، فایل `requirements.txt` و `render.yaml` باید در ریشه مخزن باشند. سپس در Render گزینه Manual Deploy و Deploy latest commit را بزنید.
