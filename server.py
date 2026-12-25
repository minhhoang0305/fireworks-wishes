"""
Pháo Hoa Bờ Sông & Đèn Trời Ước Nguyện Năm Mới — Multi-User FastAPI Server
- GET /           -> Trang Home & Cài đặt cá nhân hóa (DubaiSpire + QuartzRail)
- GET /v/{code}   -> View pháo hoa & đèn trời ước nguyện riêng theo ID và sở thích đã lưu
- Lưu trữ vĩnh viễn trên Supabase (khi cấu hình SUPABASE_URL & SUPABASE_KEY),
  tự động fallback sang spaces_data.json khi chạy local.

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

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
SPACES_FILE = BASE_DIR / "spaces_data.json"

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "").strip()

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


def merge_settings(raw: Optional[dict[str, Any]]) -> dict[str, Any]:
    merged = dict(DEFAULT_SETTINGS)
    if isinstance(raw, dict):
        for k in DEFAULT_SETTINGS:
            if k in raw:
                merged[k] = raw[k]
    return merged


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


# ===================== STORAGE LAYER (Supabase REST OR local JSON) =====================
def use_supabase() -> bool:
    return bool(SUPABASE_URL and SUPABASE_KEY)


def sb_headers(extra: Optional[dict[str, str]] = None) -> dict[str, str]:
    h = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
    }
    if extra:
        h.update(extra)
    return h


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


async def db_get_view(code: str) -> Optional[dict]:
    key = code.strip().lower()
    if use_supabase():
        async with httpx.AsyncClient(timeout=10.0) as client:
            r_view = await client.get(
                f"{SUPABASE_URL}/rest/v1/firework_views",
                params={"code": f"eq.{key}", "select": "code,owner,title,default_text,settings,created_at"},
                headers=sb_headers(),
            )
            r_view.raise_for_status()
            rows = r_view.json()
            if not rows:
                return None
            view = rows[0]

            r_wishes = await client.get(
                f"{SUPABASE_URL}/rest/v1/firework_wishes",
                params={
                    "view_code": f"eq.{key}",
                    "select": "id,sender,category,message,sky_text,created_at_label",
                    "order": "created_at.asc",
                },
                headers=sb_headers(),
            )
            r_wishes.raise_for_status()
            wishes = [
                {
                    "id": w["id"],
                    "sender": w["sender"],
                    "category": w["category"],
                    "message": w["message"],
                    "sky_text": w["sky_text"],
                    "created_at": w.get("created_at_label", ""),
                }
                for w in r_wishes.json()
            ]
            return {
                "code": view["code"],
                "owner": view["owner"],
                "title": view["title"],
                "default_text": view["default_text"],
                "settings": merge_settings(view.get("settings")),
                "created_at": view.get("created_at", ""),
                "wishes": wishes,
            }

    spaces = load_spaces_json()
    if key not in spaces:
        return None
    item = dict(spaces[key])
    item["settings"] = merge_settings(item.get("settings"))
    return {"code": key, **item}


async def db_view_exists(code: str) -> bool:
    return (await db_get_view(code)) is not None


async def db_create_view(code: str, owner: str, title: str, default_text: str, settings: dict[str, Any]) -> dict:
    clean_settings = merge_settings(settings)
    if use_supabase():
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                f"{SUPABASE_URL}/rest/v1/firework_views",
                headers=sb_headers({"Prefer": "return=representation"}),
                json={
                    "code": code,
                    "owner": owner,
                    "title": title,
                    "default_text": default_text,
                    "settings": clean_settings,
                },
            )
            res.raise_for_status()
            row = res.json()[0]
            return {
                "code": row["code"],
                "owner": row["owner"],
                "title": row["title"],
                "default_text": row["default_text"],
                "settings": merge_settings(row.get("settings")),
                "created_at": row.get("created_at", ""),
                "wishes": [],
            }

    spaces = load_spaces_json()
    spaces[code] = {
        "owner": owner,
        "title": title,
        "default_text": default_text,
        "settings": clean_settings,
        "created_at": datetime.now().strftime("%d/%m/%Y"),
        "wishes": [],
    }
    save_spaces_json(spaces)
    return {"code": code, **spaces[code]}


async def db_add_wish(code: str, wish: dict) -> dict:
    key = code.strip().lower()
    if use_supabase():
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                f"{SUPABASE_URL}/rest/v1/firework_wishes",
                headers=sb_headers({"Prefer": "return=minimal"}),
                json={
                    "id": wish["id"],
                    "view_code": key,
                    "sender": wish["sender"],
                    "category": wish["category"],
                    "message": wish["message"],
                    "sky_text": wish["sky_text"],
                    "created_at_label": wish["created_at"],
                },
            )
            res.raise_for_status()
        return wish

    spaces = load_spaces_json()
    spaces[key].setdefault("wishes", []).append(wish)
    save_spaces_json(spaces)
    return wish


async def db_delete_wish(code: str, wish_id: str) -> bool:
    key = code.strip().lower()
    if use_supabase():
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.delete(
                f"{SUPABASE_URL}/rest/v1/firework_wishes",
                params={"view_code": f"eq.{key}", "id": f"eq.{wish_id}"},
                headers=sb_headers({"Prefer": "return=representation"}),
            )
            res.raise_for_status()
            return len(res.json()) > 0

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


@app.get("/api/health")
async def health():
    return {"status": "ok", "storage": "supabase" if use_supabase() else "local_json"}


@app.get("/api/views/{code}")
async def get_view(code: str):
    view = await db_get_view(code)
    if not view:
        raise HTTPException(status_code=404, detail="Không tìm thấy view với ID này")
    return view


@app.post("/api/views")
async def create_view(payload: CreateViewPayload):
    owner = payload.owner.strip()
    if payload.custom_code.strip():
        base = slugify_code(payload.custom_code)
        code = base
        if await db_view_exists(code):
            code = f"{base}-{random_suffix(4)}"
    else:
        base = slugify_code(owner)
        code = f"{base}-{random_suffix(4)}"
        while await db_view_exists(code):
            code = f"{base}-{random_suffix(5)}"

    title = payload.title.strip() or f"Đêm Pháo Hoa của {owner}"
    default_text = payload.default_text.strip() or "HAPPY NEW YEAR"
    return await db_create_view(code, owner, title, default_text, payload.settings)


@app.post("/api/views/{code}/wishes")
async def add_wish_to_view(code: str, payload: NewYearWishPayload):
    if not await db_view_exists(code):
        raise HTTPException(status_code=404, detail="Không tìm thấy view với ID này")

    wish = {
        "id": uuid.uuid4().hex[:8],
        "sender": "Ẩn danh" if payload.anonymous else (payload.sender.strip() or "Người gửi ước nguyện"),
        "category": payload.category,
        "message": payload.message.strip(),
        "sky_text": payload.sky_text.strip(),
        "created_at": datetime.now().strftime("%d/%m %H:%M"),
    }
    await db_add_wish(code, wish)
    return {"wish": wish}


@app.delete("/api/views/{code}/wishes/{wish_id}")
async def delete_wish_from_view(code: str, wish_id: str):
    if not await db_delete_wish(code, wish_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy ước nguyện")
    return {"deleted": wish_id}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=False)
