# 위치: p01_backEnd/app.py
# 실행: python -m uvicorn app:app --host=0.0.0.0 --port=8000 --reload

import os, logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("[startup] 서버 시작")
    yield
    logger.info("[shutdown] 서버 종료")


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "https://sohobimap.vercel.app",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── 라우터 등록 ──────────────────────────────────────────────────
# mapController와 realEstateController의 엔드포인트를 모두 포함
from mapController import app as map_app
from realEstateController import app as re_app

for route in map_app.routes:
    app.routes.append(route)

for route in re_app.routes:
    app.routes.append(route)


@app.get("/health")
def health():
    return {"status": "ok"}