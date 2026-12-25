"""
Pháo Hoa Bờ Sông & Đèn Trời Ước Nguyện Năm Mới — Multi-User FastAPI Server
- GET /           -> Trang Home & Cài đặt cá nhân hóa để mỗi người tự tạo View riêng
- GET /v/{code}   -> View pháo hoa & đèn trời ước nguyện riêng theo ID và sở thích đã lưu
- Hỗ trợ lưu trữ vĩnh viễn bằng PostgreSQL (DATABASE_URL) hoặc spaces_data.json khi chạy local.

Chạy local:
    python server.py
"""

from __future__ import annotations

import json
import os
import random
import re
import string
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None
    dict_row = None

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
SPACES_FILE = BASE_DIR / "spaces_data.json"
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

app = FastAPI(title="Pháo Hoa & Ước Nguyện Năm Mới")


@app.middleware("http")
async def no_cache_static(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith(("/static/", "/v/")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


DEFAULT_SETTINGS = {
    "color_theme": "gold",
    "render_style": "hd",
    "sparkle_level": 120,
    "auto_rate": 3.5,
    "auto_launch": True,
    "show_lanterns": True,
    "sound_on": False,
}


def slugify_code(text: str) -> str:
    vn_map = str.maketrans(
        "àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"
        "ÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ",
        "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd"
        "AAAAAAAAAAAAAAAAAEEEEEEEEEEEIIIIIOOOOOOOOOOOOOOOOOUUUUUUUUUUUYYYYYD",
    )
    ascii_text = text.translate(vn_map).strip().lower().replace(" ", "-")
    cleaned = re.sub(r"[^a-z0-9\-]", "", ascii_text)
    cleaned = re.sub(r"-+", "-", cleaned).strip("-")
    return cleaned[:20] if cleaned else "view"


def random_suffix(n: int = 4) -> str:
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=n))


def default_wishes() -> list[dict]:
    return [
        {
            "id": "ny1",
            "sender": "Minh Anh",
            "category": "health",
            "message": "Chúc gia đình luôn mạnh khỏe, bình an và lúc nào cũng ngập tràn tiếng cười trong năm mới!",
            "sky_text": "BÌNH AN 2027",
            "created_at": "25/12 18:00",
        },
        {
            "id": "ny2",
            "sender": "Hoàng",
            "category": "career",
            "message": "Mong năm mới sự nghiệp bứt phá, mọi dự án đều thành công rực rỡ và gặp thật nhiều quý nhân!",
            "sky_text": "THÀNH CÔNG",
            "created_at": "25/12 18:10",
        },
    ]


# ===================== STORAGE LAYER (PostgreSQL OR JSON fallback) =====================
def use_postgres() -> bool:
    return bool(DATABASE_URL and psycopg is not None)


def pg_conn():
    url = DATABASE_URL
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return psycopg.connect(url, row_factory=dict_row)


def init_db() -> None:
    if not use_postgres():
        return
    with pg_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS firework_views (
                    code TEXT PRIMARY KEY,
                    owner TEXT NOT NULL,
                    title TEXT NOT NULL,
                    default_text TEXT NOT NULL DEFAULT 'HAPPY NEW YEAR',
                    settings_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );
                ALTER TABLE firework_views ADD COLUMN IF NOT EXISTS settings_json TEXT NOT NULL DEFAULT '{}';
                CREATE TABLE IF NOT EXISTS firework_wishes (
                    id TEXT PRIMARY KEY,
                    view_code TEXT NOT NULL REFERENCES firework_views(code) ON DELETE CASCADE,
                    sender TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'special',
                    message TEXT NOT NULL,
                    sky_text TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )
            cur.execute("SELECT 1 FROM firework_views WHERE code = %s", ("tet-2027",))
            if cur.fetchone() is None:
                cur.execute(
                    "INSERT INTO firework_views (code, owner, title, default_text, settings_json, created_at) VALUES (%s,%s,%s,%s,%s,%s)",
                    (
                        "tet-2027",
                        "Cộng đồng",
                        "Pháo Hoa & Ước Nguyện 2027",
                        "HAPPY NEW YEAR",
                        json.dumps(DEFAULT_SETTINGS),
                        datetime.now().strftime("%d/%m/%Y"),
                    ),
                )
                for w in default_wishes():
                    cur.execute(
                        "INSERT INTO firework_wishes (id, view_code, sender, category, message, sky_text, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                        (w["id"], "tet-2027", w["sender"], w["category"], w["message"], w["sky_text"], w["created_at"]),
                    )
        conn.commit()


def load_spaces_json() -> dict:
    if SPACES_FILE.exists():
        try:
            data = json.loads(SPACES_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data:
                return data
        except Exception:
            pass
    spaces = {
        "tet-2027": {
            "owner": "Cộng đồng",
            "title": "Pháo Hoa & Ước Nguyện 2027",
            "default_text": "HAPPY NEW YEAR",
            "settings": dict(DEFAULT_SETTINGS),
            "created_at": datetime.now().strftime("%d/%m/%Y"),
            "wishes": default_wishes(),
        }
    }
    save_spaces_json(spaces)
    return spaces


def save_spaces_json(spaces: dict) -> None:
    SPACES_FILE.write_text(json.dumps(spaces, ensure_ascii=False, indent=2), encoding="utf-8")


def merge_settings(raw: Optional[dict[str, Any]]) -> dict[str, Any]:
    merged = dict(DEFAULT_SETTINGS)
    if isinstance(raw, dict):
        for k in DEFAULT_SETTINGS:
            if k in raw:
                merged[k] = raw[k]
    return merged


def db_get_view(code: str) -> Optional[dict]:
    key = code.strip().lower()
    if use_postgres():
        with pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT code, owner, title, default_text, settings_json, created_at FROM firework_views WHERE code = %s",
                    (key,),
                )
                view = cur.fetchone()
                if not view:
                    return None
                cur.execute(
                    "SELECT id, sender, category, message, sky_text, created_at FROM firework_wishes WHERE view_code = %s ORDER BY ctid ASC",
                    (key,),
                )
                wishes = cur.fetchall()
                try:
                    s_obj = json.loads(view.pop("settings_json", "{}") or "{}")
                except Exception:
                    s_obj = {}
                return {**view, "settings": merge_settings(s_obj), "wishes": wishes}

    spaces = load_spaces_json()
    if key not in spaces:
        return None
    item = dict(spaces[key])
    item["settings"] = merge_settings(item.get("settings"))
    return {"code": key, **item}


def db_view_exists(code: str) -> bool:
    return db_get_view(code) is not None


def db_create_view(code: str, owner: str, title: str, default_text: str, settings: dict[str, Any]) -> dict:
    created_at = datetime.now().strftime("%d/%m/%Y")
    clean_settings = merge_settings(settings)
    if use_postgres():
        with pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO firework_views (code, owner, title, default_text, settings_json, created_at) VALUES (%s,%s,%s,%s,%s,%s)",
                    (code, owner, title, default_text, json.dumps(clean_settings), created_at),
                )
            conn.commit()
        return {
            "code": code,
            "owner": owner,
            "title": title,
            "default_text": default_text,
            "settings": clean_settings,
            "created_at": created_at,
            "wishes": [],
        }

    spaces = load_spaces_json()
    spaces[code] = {
        "owner": owner,
        "title": title,
        "default_text": default_text,
        "settings": clean_settings,
        "created_at": created_at,
        "wishes": [],
    }
    save_spaces_json(spaces)
    return {"code": code, **spaces[code]}


def db_add_wish(code: str, wish: dict) -> dict:
    key = code.strip().lower()
    if use_postgres():
        with pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO firework_wishes (id, view_code, sender, category, message, sky_text, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    (wish["id"], key, wish["sender"], wish["category"], wish["message"], wish["sky_text"], wish["created_at"]),
                )
            conn.commit()
        return wish

    spaces = load_spaces_json()
    spaces[key].setdefault("wishes", []).append(wish)
    save_spaces_json(spaces)
    return wish


def db_delete_wish(code: str, wish_id: str) -> bool:
    key = code.strip().lower()
    if use_postgres():
        with pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM firework_wishes WHERE view_code = %s AND id = %s", (key, wish_id))
                deleted = cur.rowcount > 0
            conn.commit()
        return deleted

    spaces = load_spaces_json()
    if key not in spaces:
        return False
    wishes = spaces[key].get("wishes", [])
    new_list = [w for w in wishes if w.get("id") != wish_id]
    if len(new_list) == len(wishes):
        return False
    spaces[key]["wishes"] = new_list
    save_spaces_json(spaces)
    return True


@app.on_event("startup")
async def on_startup():
    if use_postgres():
        init_db()


# ===================== API SCHEMAS & ROUTES =====================
class CreateViewPayload(BaseModel):
    owner: str = Field(..., min_length=1, max_length=40)
    title: str = Field("", max_length=60)
    custom_code: str = Field("", max_length=24)
    default_text: str = Field("HAPPY NEW YEAR", max_length=26)
    settings: dict[str, Any] = Field(default_factory=dict)


class NewYearWishPayload(BaseModel):
    sender: str = ""
    anonymous: bool = False
    category: str = "special"
    message: str = Field(..., min_length=1, max_length=400)
    sky_text: str = Field("", max_length=26)


@app.get("/")
async def home_page():
    return FileResponse(STATIC_DIR / "home.html")


@app.get("/v/{code}")
async def view_page(code: str):
    return FileResponse(STATIC_DIR / "fireworks.html")


@app.get("/api/views/{code}")
async def get_view(code: str):
    view = db_get_view(code)
    if not view:
        raise HTTPException(status_code=404, detail="Không tìm thấy view với ID này")
    return view


@app.post("/api/views")
async def create_view(payload: CreateViewPayload):
    owner = payload.owner.strip()
    if payload.custom_code.strip():
        base = slugify_code(payload.custom_code)
        code = base
        if db_view_exists(code):
            code = f"{base}-{random_suffix(4)}"
    else:
        base = slugify_code(owner)
        code = f"{base}-{random_suffix(4)}"
        while db_view_exists(code):
            code = f"{base}-{random_suffix(5)}"

    title = payload.title.strip() or f"Đêm Pháo Hoa của {owner}"
    default_text = payload.default_text.strip() or "HAPPY NEW YEAR"
    return db_create_view(code, owner, title, default_text, payload.settings)


@app.post("/api/views/{code}/wishes")
async def add_wish_to_view(code: str, payload: NewYearWishPayload):
    if not db_view_exists(code):
        raise HTTPException(status_code=404, detail="Không tìm thấy view với ID này")

    wish = {
        "id": uuid.uuid4().hex[:8],
        "sender": "Ẩn danh" if payload.anonymous else (payload.sender.strip() or "Người gửi ước nguyện"),
        "category": payload.category,
        "message": payload.message.strip(),
        "sky_text": payload.sky_text.strip(),
        "created_at": datetime.now().strftime("%d/%m %H:%M"),
    }
    db_add_wish(code, wish)
    return {"wish": wish}


@app.delete("/api/views/{code}/wishes/{wish_id}")
async def delete_wish_from_view(code: str, wish_id: str):
    if not db_delete_wish(code, wish_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy ước nguyện")
    return {"deleted": wish_id}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=False)
