from __future__ import annotations

import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = Path(__file__).resolve().parent / "static"
DATA_DIR = ROOT / "data"
PROJECTS_DIR = DATA_DIR / "projects"
ASSETS_DIR = DATA_DIR / "assets"
PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR.mkdir(parents=True, exist_ok=True)

APP_VERSION = "0.6.0"
MAX_VIDEO_BYTES = 250 * 1024 * 1024
ALLOWED_EXTENSIONS = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}

app = FastAPI(
    title="VENDO AI VIDEO STUDIO",
    version=APP_VERSION,
    description="Responsive MVP backend for VENDO AI VIDEO STUDIO",
)

# The frontend and API are served from the same origin. CORS is intentionally
# not opened to every origin; add trusted origins here only if a separate UI is deployed.
app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def project_path(project_id: str) -> Path:
    try:
        uuid.UUID(project_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=404, detail="Project not found")
    return PROJECTS_DIR / f"{project_id}.json"


def load_project(project_id: str) -> dict:
    path = project_path(project_id)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="Project data could not be read")


def save_project(project: dict) -> None:
    path = project_path(project["id"])
    temp_path = path.with_suffix(".tmp")
    temp_path.write_text(
        json.dumps(project, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temp_path.replace(path)


def validate_website_url(value: str) -> str:
    value = value.strip()
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(
            status_code=400,
            detail="لینک سایت باید با http:// یا https:// شروع شود.",
        )
    return value


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def home():
    return FileResponse(
        STATIC_DIR / "index.html",
        media_type="text/html",
        headers={"Cache-Control": "no-store"},
    )


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest():
    return FileResponse(
        STATIC_DIR / "manifest.webmanifest",
        media_type="application/manifest+json",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"},
    )


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "product": "VENDO AI VIDEO STUDIO",
        "version": APP_VERSION,
        "storage": "local_ephemeral_on_free_host",
    }


@app.get("/api/projects")
def list_projects():
    projects = []
    for path in PROJECTS_DIR.glob("*.json"):
        try:
            projects.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    projects.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return projects


@app.post("/api/projects")
async def create_project(
    brand_name: str = Form(...),
    website_url: str = Form(...),
    reference_video: UploadFile = File(...),
):
    brand_name = brand_name.strip()
    if not brand_name:
        raise HTTPException(status_code=400, detail="نام برند الزامی است.")

    website_url = validate_website_url(website_url)
    filename = Path(reference_video.filename or "").name
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="فرمت ویدئو پشتیبانی نمی‌شود. MP4، MOV، M4V، WEBM یا MKV انتخاب کنید.",
        )

    project_id = str(uuid.uuid4())
    asset_name = f"{project_id}_reference{extension}"
    destination = ASSETS_DIR / asset_name
    total = 0

    try:
        with destination.open("wb") as output:
            while True:
                chunk = await reference_video.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_VIDEO_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="حجم ویدئو بیشتر از سقف آزمایشی ۲۵۰ مگابایت است.",
                    )
                output.write(chunk)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await reference_video.close()

    if total == 0:
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="فایل ویدئو خالی است.")

    project = {
        "id": project_id,
        "brand_name": brand_name,
        "website_url": website_url,
        "reference_video": f"/assets/{asset_name}",
        "reference_filename": filename,
        "reference_size_bytes": total,
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "status": "uploaded",
        "analysis_status": "not_connected",
        "menu_status": "not_imported",
        "approval_status": "not_ready",
        "render_status": "not_started",
        "menu_items": [],
        "scenes": [],
        "notes": [
            "نسخه MVP: موتور تحلیل خودکار هوش مصنوعی هنوز متصل نشده است.",
            "استخراج منو از وب‌سایت نیازمند اتصال به سرویس استخراج و بررسی صحت اطلاعات است.",
            "فایل‌های این نسخه آزمایشی روی فضای محلی سرویس ذخیره می‌شوند و ممکن است با راه‌اندازی مجدد سرویس رایگان پاک شوند."
        ],
    }
    save_project(project)
    return project


@app.get("/api/projects/{project_id}")
def get_project(project_id: str):
    return load_project(project_id)


class ScenesPayload(BaseModel):
    scenes: list = Field(default_factory=list)


class MenuPayload(BaseModel):
    menu_items: list = Field(default_factory=list)


@app.put("/api/projects/{project_id}/scenes")
def update_scenes(project_id: str, payload: ScenesPayload):
    project = load_project(project_id)
    project["scenes"] = payload.scenes
    project["analysis_status"] = "review_ready"
    project["status"] = "review"
    project["updated_at"] = now_iso()
    save_project(project)
    return project


@app.put("/api/projects/{project_id}/menu")
def update_menu(project_id: str, payload: MenuPayload):
    project = load_project(project_id)
    project["menu_items"] = payload.menu_items
    project["menu_status"] = "manually_updated"
    project["updated_at"] = now_iso()
    save_project(project)
    return project


@app.post("/api/projects/{project_id}/approve")
def approve_project(project_id: str):
    project = load_project(project_id)
    if not project.get("scenes"):
        raise HTTPException(
            status_code=400,
            detail="ابتدا سکانس‌ها را اضافه و ذخیره کنید.",
        )
    project["approval_status"] = "approved"
    project["status"] = "approved"
    project["updated_at"] = now_iso()
    save_project(project)
    return project


@app.post("/api/projects/{project_id}/import-samcoffee-sample")
def import_samcoffee_sample(project_id: str):
    project = load_project(project_id)
    project["menu_source"] = project["website_url"]
    project["menu_status"] = "sample_data_requires_verification"
    project["menu_items"] = [
        {
            "name": "تست آووکادو",
            "price": 815000,
            "price_text": "۸۱۵٬۰۰۰ تومان",
            "price_type": "fixed",
            "description": "",
            "image_url": "https://img.delino.com/get/600/3/Image/Restaurant/Food/slldzhg5.byq_560x350.jpg?v=1",
            "source": "previous_sample_data",
            "verified_by_user": False,
        },
        {
            "name": "ترکیش اگز",
            "price": 615000,
            "price_text": "۶۱۵٬۰۰۰ تومان",
            "price_type": "fixed",
            "description": "",
            "image_url": "https://img.delino.com/get/600/3/Image/Restaurant/Food/kx3b1jqa.adm_560x350.jpg?v=1",
            "source": "previous_sample_data",
            "verified_by_user": False,
        },
        {
            "name": "سیمیت پنیرو تخم مرغ",
            "price": 570000,
            "price_text": "۵۷۰٬۰۰۰ تومان",
            "price_type": "fixed",
            "description": "پنیر، بیکن، تخم مرغ آبپز، تربچه",
            "image_url": "https://img.delino.com/get/600/3/Image/Restaurant/Food/ltt2mpj1.p5o_560x350.jpg?v=1",
            "source": "previous_sample_data",
            "verified_by_user": False,
        },
        {
            "name": "اوتمیل با شیر فندق",
            "price": 490000,
            "price_text": "از ۴۹۰٬۰۰۰ تومان",
            "price_type": "starting_at",
            "description": "",
            "image_url": "https://img.delino.com/get/600/3/Image/Restaurant/Food/allnzwit.3il_560x350.jpg?v=1",
            "source": "previous_sample_data",
            "verified_by_user": False,
        },
        {
            "name": "پودینگ چیا با گرانولا",
            "price": 540000,
            "price_text": "۵۴۰٬۰۰۰ تومان",
            "price_type": "fixed",
            "description": "ماست میوه‌ای، کنفی بری، پودینگ چیا",
            "image_url": "https://img.delino.com/get/600/3/Image/Restaurant/Food/amg3rvzw.dxt_560x350.jpg?v=1",
            "source": "previous_sample_data",
            "verified_by_user": False,
        },
    ]
    project["updated_at"] = now_iso()
    save_project(project)
    return project


@app.post("/api/projects/{project_id}/render-draft")
def render_draft(project_id: str):
    project = load_project(project_id)
    raise HTTPException(
        status_code=501,
        detail="موتور رندر ویدئو هنوز به این نسخه آزمایشی متصل نشده است.",
    )
