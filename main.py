from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone
import json, shutil, subprocess

BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "data"
PROJECTS = DATA / "projects"
ASSETS = DATA / "assets"
PROJECTS.mkdir(parents=True, exist_ok=True)
ASSETS.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="VENDO AI VIDEO STUDIO API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict to your deployed frontend domain before production.
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/assets", StaticFiles(directory=str(ASSETS)), name="assets")
STATIC = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")

@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")

@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json")

@app.get("/sw.js")
def service_worker():
    return FileResponse(STATIC / "sw.js", media_type="application/javascript")

def project_file(pid: str) -> Path:
    return PROJECTS / f"{pid}.json"

def load_project(pid: str):
    p = project_file(pid)
    if not p.exists():
        raise HTTPException(404, "Project not found")
    return json.loads(p.read_text(encoding="utf-8"))

def save_project(data):
    project_file(data["id"]).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

@app.get("/api/health")
def health():
    return {"ok": True, "product": "VENDO AI VIDEO STUDIO", "version": "0.1.0"}

@app.post("/api/projects")
async def create_project(
    brand_name: str = Form(...),
    website_url: str = Form(...),
    reference_video: UploadFile = File(...)
):
    if not reference_video.filename:
        raise HTTPException(400, "Reference video filename is required")
    suffix = Path(reference_video.filename).suffix.lower()
    allowed = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
    if suffix not in allowed:
        raise HTTPException(400, f"Unsupported video extension: {suffix}")
    pid = str(uuid4())
    dest = ASSETS / f"{pid}_reference{suffix}"
    with dest.open("wb") as out:
        shutil.copyfileobj(reference_video.file, out)

    project = {
        "id": pid,
        "brand_name": brand_name.strip(),
        "website_url": website_url.strip(),
        "reference_video": f"/assets/{dest.name}",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "uploaded",
        "analysis_status": "pending",
        "approval_status": "not_ready",
        "render_status": "not_started",
        "menu_items": [],
        "scenes": [],
        "notes": [
            "MVP scaffold: automated AI scene analysis is not connected yet.",
            "Menu extraction is pending an authorized website/API adapter."
        ]
    }
    # Basic metadata extraction, if ffprobe is installed.
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(dest)],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0:
            project["media_metadata"] = json.loads(result.stdout)
    except (FileNotFoundError, subprocess.TimeoutExpired, json.JSONDecodeError):
        project["media_metadata"] = None
    save_project(project)
    return project

@app.get("/api/projects")
def list_projects():
    rows = []
    for p in PROJECTS.glob("*.json"):
        try: rows.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception: pass
    return sorted(rows, key=lambda x: x.get("created_at", ""), reverse=True)

@app.get("/api/projects/{pid}")
def get_project(pid: str):
    return load_project(pid)

@app.put("/api/projects/{pid}/scenes")
async def update_scenes(pid: str, payload: dict):
    project = load_project(pid)
    scenes = payload.get("scenes")
    if not isinstance(scenes, list):
        raise HTTPException(400, "'scenes' must be an array")
    project["scenes"] = scenes
    project["analysis_status"] = "review_ready"
    project["status"] = "review"
    save_project(project)
    return project

@app.put("/api/projects/{pid}/menu")
async def update_menu(pid: str, payload: dict):
    project = load_project(pid)
    items = payload.get("menu_items")
    if not isinstance(items, list):
        raise HTTPException(400, "'menu_items' must be an array")
    project["menu_items"] = items
    save_project(project)
    return project

@app.post("/api/projects/{pid}/approve")
def approve_project(pid: str):
    project = load_project(pid)
    if not project.get("scenes"):
        raise HTTPException(400, "Add or analyze scenes before approval.")
    project["approval_status"] = "approved"
    project["status"] = "approved"
    save_project(project)
    return project

@app.post("/api/projects/{pid}/render-draft")
def render_draft(pid: str):
    project = load_project(pid)
    if project.get("approval_status") != "approved":
        raise HTTPException(400, "Project must be approved before rendering.")
    source_url = project["reference_video"]
    source = ASSETS / Path(source_url).name
    output = ASSETS / f"{pid}_draft.mp4"
    try:
        cmd = ["ffmpeg", "-y", "-i", str(source), "-vf", "scale='min(1080,iw)':-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", str(output)]
        run = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if run.returncode != 0:
            raise HTTPException(500, "FFmpeg render failed. Check FFmpeg installation and input codec.")
    except FileNotFoundError:
        raise HTTPException(501, "FFmpeg is not installed. Install FFmpeg to enable draft rendering.")
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Draft render timed out.")
    project["render_status"] = "draft_ready"
    project["draft_video"] = f"/assets/{output.name}"
    project["status"] = "draft_ready"
    save_project(project)
    return project


@app.post("/api/projects/{pid}/import-samcoffee-sample")
def import_samcoffee_sample(pid: str):
    project = load_project(pid)
    project["menu_source"] = "https://order.samcoffeeroasters.com/order/samcafe-farmanieh"
    project["menu_source_checked_at"] = datetime.now(timezone.utc).isoformat()
    project["menu_items"] = [
        {
            "name": "تست آووکادو",
            "price": 815000,
            "price_text": "۸۱۵٬۰۰۰ تومان",
            "price_type": "fixed",
            "description": "",
            "image_url": "https://img.delino.com/get/600/3/Image/Restaurant/Food/slldzhg5.byq_560x350.jpg?v=1",
            "source": "restaurant_menu",
            "verified_by_user": False
        },
        {
            "name": "ترکیش اگز",
            "price": 615000,
            "price_text": "۶۱۵٬۰۰۰ تومان",
            "price_type": "fixed",
            "description": "",
            "image_url": "https://img.delino.com/get/600/3/Image/Restaurant/Food/kx3b1jqa.adm_560x350.jpg?v=1",
            "source": "restaurant_menu",
            "verified_by_user": False
        },
        {
            "name": "سیمیت پنیرو تخم مرغ",
            "price": 570000,
            "price_text": "۵۷۰٬۰۰۰ تومان",
            "price_type": "fixed",
            "description": "پنیر، بیکن، تخم مرغ آبپز، تربچه",
            "image_url": "https://img.delino.com/get/600/3/Image/Restaurant/Food/ltt2mpj1.p5o_560x350.jpg?v=1",
            "source": "restaurant_menu",
            "verified_by_user": False
        },
        {
            "name": "اوتمیل با شیر فندق",
            "price": 490000,
            "price_text": "از ۴۹۰٬۰۰۰ تومان",
            "price_type": "starting_at",
            "description": "",
            "image_url": "https://img.delino.com/get/600/3/Image/Restaurant/Food/allnzwit.3il_560x350.jpg?v=1",
            "source": "restaurant_menu",
            "verified_by_user": False
        },
        {
            "name": "پودینگ چیا با گرانولا",
            "price": 540000,
            "price_text": "۵۴۰٬۰۰۰ تومان",
            "price_type": "fixed",
            "description": "ماست میوه‌ای، کنفی بری، پودینگ چیا",
            "image_url": "https://img.delino.com/get/600/3/Image/Restaurant/Food/amg3rvzw.dxt_560x350.jpg?v=1",
            "source": "restaurant_menu",
            "verified_by_user": False
        }
    ]
    project["menu_status"] = "sample_imported_needs_review"
    save_project(project)
    return project
