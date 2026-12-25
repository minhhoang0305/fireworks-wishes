"""
Pháo Hoa Bờ Sông & Đèn Trời Ước Nguyện Năm Mới — Multi-User FastAPI Server
Hỗ trợ nhiều người dùng cùng lúc, mỗi người tạo 1 view riêng với đường dẫn chia sẻ (/v/<mã-riêng>).

Chạy server (mở cho mạng LAN / Tunnel chia sẻ):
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

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
SPACES_FILE = BASE_DIR / "spaces_data.json"
LEGACY_WISHES_FILE = BASE_DIR / "newyear_wishes.json"

app = FastAPI(title="Pháo Hoa & Ước Nguyện Năm Mới")


@app.middleware("http")
async def no_cache_static(request: Request, call_next):
    response = await call_next(request)
    if request.url.path in ("/",) or request.url.path.startswith(("/static/", "/v/")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def slugify_code(text: str) -> str:
    # Remove Vietnamese diacritics roughly for clean URL slugs
    vn_map = str.maketrans(
        "àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"
        "ÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ",
        "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd"
        "AAAAAAAAAAAAAAAAAEEEEEEEEEEEIIIIIOOOOOOOOOOOOOOOOOUUUUUUUUUUUYYYYYD",
    )
    ascii_text = text.translate(vn_map).strip().lower().replace(" ", "-")
    cleaned = re.sub(r"[^a-z0-9\-]", "", ascii_text)
    cleaned = re.sub(r"-+", "-", cleaned).strip("-")
    return cleaned[:24] if cleaned else "".join(random.choices(string.ascii_lowercase + string.digits, k=6))


def default_spaces() -> dict:
    wishes = [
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
    # Migrate existing wishes if present
    if LEGACY_WISHES_FILE.exists():
        try:
            old = json.loads(LEGACY_WISHES_FILE.read_text(encoding="utf-8"))
            if isinstance(old, list) and old:
                wishes = old
        except Exception:
            pass
    return {
        "tet-2027": {
            "owner": "Cộng đồng",
            "title": "Pháo Hoa & Ước Nguyện 2027",
            "default_text": "HAPPY NEW YEAR",
            "created_at": datetime.now().strftime("%d/%m/%Y"),
            "wishes": wishes,
        }
    }


def load_spaces() -> dict:
    if SPACES_FILE.exists():
        try:
            data = json.loads(SPACES_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data:
                return data
        except Exception:
            pass
    spaces = default_spaces()
    save_spaces(spaces)
    return spaces


def save_spaces(spaces: dict) -> None:
    SPACES_FILE.write_text(json.dumps(spaces, ensure_ascii=False, indent=2), encoding="utf-8")


class CreateViewPayload(BaseModel):
    owner: str = Field(..., min_length=1, max_length=40)
    title: str = Field("", max_length=60)
    custom_code: str = Field("", max_length=24)
    default_text: str = Field("HAPPY NEW YEAR", max_length=26)


class NewYearWishPayload(BaseModel):
    sender: str = ""
    anonymous: bool = False
    category: str = "special"
    message: str = Field(..., min_length=1, max_length=400)
    sky_text: str = Field("", max_length=26)


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "fireworks.html")


@app.get("/v/{code}")
async def view_page(code: str):
    return FileResponse(STATIC_DIR / "fireworks.html")


@app.get("/api/views/{code}")
async def get_view(code: str):
    spaces = load_spaces()
    key = code.strip().lower()
    if key not in spaces:
        raise HTTPException(status_code=404, detail="Không tìm thấy không gian với mã này")
    return {"code": key, **spaces[key]}


@app.post("/api/views")
async def create_view(payload: CreateViewPayload):
    spaces = load_spaces()
    owner = payload.owner.strip()
    if payload.custom_code.strip():
        code = slugify_code(payload.custom_code)
        if code in spaces:
            code = f"{code}-{random.randint(10, 99)}"
    else:
        code = slugify_code(f"{owner}-{random.randint(10, 99)}")
        while code in spaces:
            code = slugify_code(f"{owner}-{random.randint(100, 999)}")

    title = payload.title.strip() or f"Đêm Pháo Hoa của {owner}"
    spaces[code] = {
        "owner": owner,
        "title": title,
        "default_text": payload.default_text.strip() or "HAPPY NEW YEAR",
        "created_at": datetime.now().strftime("%d/%m/%Y"),
        "wishes": [],
    }
    save_spaces(spaces)
    return {"code": code, **spaces[code]}


@app.post("/api/views/{code}/wishes")
async def add_wish_to_view(code: str, payload: NewYearWishPayload):
    spaces = load_spaces()
    key = code.strip().lower()
    if key not in spaces:
        raise HTTPException(status_code=404, detail="Không tìm thấy không gian này")

    wish = {
        "id": uuid.uuid4().hex[:8],
        "sender": "Ẩn danh" if payload.anonymous else (payload.sender.strip() or "Người gửi ước nguyện"),
        "category": payload.category,
        "message": payload.message.strip(),
        "sky_text": payload.sky_text.strip(),
        "created_at": datetime.now().strftime("%d/%m %H:%M"),
    }
    spaces[key].setdefault("wishes", []).append(wish)
    save_spaces(spaces)
    return {"wish": wish, "total": len(spaces[key]["wishes"])}


@app.delete("/api/views/{code}/wishes/{wish_id}")
async def delete_wish_from_view(code: str, wish_id: str):
    spaces = load_spaces()
    key = code.strip().lower()
    if key not in spaces:
        raise HTTPException(status_code=404, detail="Không tìm thấy không gian này")
    wishes = spaces[key].get("wishes", [])
    new_list = [w for w in wishes if w.get("id") != wish_id]
    if len(new_list) == len(wishes):
        raise HTTPException(status_code=404, detail="Không tìm thấy ước nguyện")
    spaces[key]["wishes"] = new_list
    save_spaces(spaces)
    return {"deleted": wish_id}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=False)
