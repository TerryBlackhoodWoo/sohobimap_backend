# 위치: p01_backEnd/mapController.py
# 실행: python -m uvicorn mapController:app --host=0.0.0.0 --port=8681 --reload

import os, httpx, asyncio, logging
from contextlib import asynccontextmanager
from typing import Optional

import math as _math

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from DAO.mapInfoDAO import MapInfoDAO
from DAO.landmarkDAO import LandmarkDAO

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def _clean(obj):
    if isinstance(obj, float) and (_math.isnan(obj) or _math.isinf(obj)):
        return None
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    return obj


mDAO = MapInfoDAO()
lmDAO = LandmarkDAO()

VWORLD_KEY = os.getenv("VWORLD_API_KEY", "")
KAKAO_REST_KEY = os.getenv("KAKAO_REST_KEY", "")

LAND_USE_COLORS = {
    "중심상업지역": {"bg": "#DBEAFE", "text": "#1D4ED8", "level": 3},
    "일반상업지역": {"bg": "#DBEAFE", "text": "#2563EB", "level": 3},
    "근린상업지역": {"bg": "#EFF6FF", "text": "#3B82F6", "level": 2},
    "유통상업지역": {"bg": "#EFF6FF", "text": "#3B82F6", "level": 2},
    "준주거지역": {"bg": "#F0F9FF", "text": "#0284C7", "level": 2},
    "제1종전용주거지역": {"bg": "#F5F5F5", "text": "#888", "level": 0},
    "제2종전용주거지역": {"bg": "#F5F5F5", "text": "#888", "level": 0},
    "제1종일반주거지역": {"bg": "#F5F5F5", "text": "#777", "level": 0},
    "제2종일반주거지역": {"bg": "#F5F5F5", "text": "#777", "level": 0},
    "제3종일반주거지역": {"bg": "#F5F5F5", "text": "#777", "level": 0},
    "전용공업지역": {"bg": "#FFF7ED", "text": "#C2410C", "level": 1},
    "일반공업지역": {"bg": "#FFF7ED", "text": "#EA580C", "level": 1},
    "준공업지역": {"bg": "#FFF7ED", "text": "#F97316", "level": 1},
    "보전녹지지역": {"bg": "#F0FDF4", "text": "#16A34A", "level": 0},
    "생산녹지지역": {"bg": "#F0FDF4", "text": "#16A34A", "level": 0},
    "자연녹지지역": {"bg": "#F0FDF4", "text": "#22C55E", "level": 1},
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    logger.info("[shutdown] 서버 종료")


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://10.1.92.100:3000",
        "http://192.168.9.4:5173",
        "http://195.168.9.5:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/map/nearby")
def getNearbyStores(lat: float, lng: float, radius: float = 500, limit: int = 500, category: Optional[str] = None):
    try:
        result = mDAO.getNearbyByCategory(lat, lng, category, radius, limit) if category else mDAO.getNearbyStores(lat, lng, radius, limit)
        return {"count": len(result), "stores": _clean(result)}
    except Exception as e:
        return {"error": str(e), "count": 0, "stores": []}


@app.get("/map/stores-by-dong")
def getStoresByDong(adm_cd: str):
    try:
        result = mDAO.getStoresByAdmCd(adm_cd)
        logger.info(f"[stores-by-dong] adm_cd={adm_cd} → {len(result)}건")
        return {"count": len(result), "stores": _clean(result)}
    except Exception as e:
        logger.error(f"[stores-by-dong] {e}")
        return {"error": str(e), "count": 0, "stores": []}


@app.get("/map/stores-by-building")
def getStoresByBuilding(road_addr: str, store_nm: str = "", exclude_id: str = ""):
    try:
        result = mDAO.getStoresByBuilding(road_addr, store_nm or None, exclude_id or None)
        return {"count": len(result), "stores": _clean(result)}
    except Exception as e:
        logger.error(f"[stores-by-building] {e}")
        return {"error": str(e), "count": 0, "stores": []}


@app.get("/map/nearby-bbox")
def getNearbyInBbox(min_lng: float, min_lat: float, max_lng: float, max_lat: float, limit: int = 1000):
    try:
        import math
        center_lat = (min_lat + max_lat) / 2
        center_lng = (min_lng + max_lng) / 2
        lat_r = (max_lat - min_lat) / 2 * 111320
        lng_r = (max_lng - min_lng) / 2 * 111320 * math.cos(math.radians(center_lat))
        radius = max(lat_r, lng_r)
        result = mDAO.getNearbyStores(center_lat, center_lng, radius, limit)
        filtered = [s for s in result if s.get("경도") and s.get("위도") and min_lng <= float(s["경도"]) <= max_lng and min_lat <= float(s["위도"]) <= max_lat]
        return {"count": len(filtered), "stores": filtered}
    except Exception as e:
        logger.error(f"[nearby-bbox] {e}")
        return {"error": str(e), "count": 0, "stores": []}


@app.get("/map/categories")
def getCategories():
    try:
        return {"categories": mDAO.getCategories()}
    except Exception as e:
        return {"error": str(e), "categories": []}


@app.get("/map/landmarks")
def getLandmarks(lat: float = None, lng: float = None, adm_cd: str = None, radius: float = 1.0, types: str = ""):
    try:
        type_list = [t.strip() for t in types.split(",") if t.strip()] if types else None
        if lat and lng:
            result = lmDAO.get_nearby(lat, lng, radius)
        elif adm_cd:
            result = lmDAO.get_by_adm_cd(adm_cd, type_list)
        else:
            result = lmDAO.get_all(type_list)
        if type_list and adm_cd:
            result = [r for r in result if str(r["content_type_id"]) in type_list]
        return {"count": len(result), "landmarks": result}
    except Exception as e:
        logger.error(f"[landmarks] {e}")
        return {"count": 0, "landmarks": [], "error": str(e)}


@app.get("/map/festivals")
async def getFestivals(adm_cd: str = None, lat: float = None, lng: float = None):
    KTO_KEY = os.getenv("KTO_GW_INFO_KEY", "")
    sgg_cd = adm_cd[:5] if adm_cd else None
    try:
        from datetime import datetime, timedelta
        today = datetime.now()
        params = {
            "serviceKey": KTO_KEY, "numOfRows": 100, "pageNo": 1,
            "MobileOS": "ETC", "MobileApp": "SOHOBI", "areaCode": "1",
            "contentTypeId": "15", "eventStartDate": today.strftime("%Y%m%d"),
            "eventEndDate": (today + timedelta(days=90)).strftime("%Y%m%d"), "_type": "xml",
        }
        if sgg_cd:
            params["sigunguCode"] = sgg_cd
        async with httpx.AsyncClient() as client:
            r = await client.get("https://apis.data.go.kr/B551011/KorService2/areaBasedList2", params=params, timeout=10)
        import xml.etree.ElementTree as ET
        root = ET.fromstring(r.text)
        items = root.findall(".//item")
        result = [{"content_id": (item.findtext("contentid") or "").strip(), "title": (item.findtext("title") or "").strip(), "addr": (item.findtext("addr1") or "").strip(), "lng": float(item.findtext("mapx") or 0) or None, "lat": float(item.findtext("mapy") or 0) or None, "image": (item.findtext("firstimage") or "").strip() or None, "start_date": (item.findtext("eventstartdate") or "").strip(), "end_date": (item.findtext("eventenddate") or "").strip()} for item in items]
        return {"count": len(result), "festivals": result}
    except Exception as e:
        logger.error(f"[festivals] {e}")
        return {"count": 0, "festivals": [], "error": str(e)}


@app.get("/map/schools")
def getSchools(adm_cd: str = None, sgg_nm: str = "", school_type: str = ""):
    try:
        if adm_cd and not sgg_nm:
            gu = mDAO.get_gu_nm_by_adm_cd(adm_cd) if hasattr(mDAO, "get_gu_nm_by_adm_cd") else ""
            sgg_nm = gu or ""
        result = lmDAO.get_schools_by_sgg(sgg_nm, school_type or None)
        return {"count": len(result), "schools": result}
    except Exception as e:
        logger.error(f"[schools] {e}")
        return {"count": 0, "schools": [], "error": str(e)}


@app.get("/map/sdot/sensors")
def getSdotSensors():
    try:
        from DAO.baseDAO import BaseDAO
        class _DAO(BaseDAO):
            pass
        dao = _DAO()
        rows = dao._query("SELECT SEQ, SENSOR_CD, SERIAL_NO, ADDR, LAT, LNG FROM SDOT_SENSOR ORDER BY SEQ", [])
        data = [{"seq": r[0], "sensor_cd": r[1], "serial_no": r[2], "addr": r[3], "lat": float(r[4]) if r[4] else None, "lng": float(r[5]) if r[5] else None} for r in rows if r[4] and r[5]]
        return {"count": len(data), "sensors": data}
    except Exception as e:
        logger.error(f"[sdot/sensors] {e}")
        return {"count": 0, "sensors": []}


@app.get("/map/dong-density")
async def getDongDensity(sido: str, sigg: str, dong: str):
    try:
        return mDAO.getDongDensity(sido=sido, sigg=sigg, dong=dong)
    except Exception as e:
        return {"error": str(e), "total": 0, "level": 0, "cat_counts": {}}


@app.get("/map/status")
def getStatus():
    try:
        return mDAO.getStatus()
    except Exception as e:
        return {"error": str(e)}


@app.post("/map/reload-cache")
async def reloadCache(table: Optional[str] = None):
    return mDAO.reloadCache(table)


@app.get("/map/cache-status")
async def cacheStatus():
    return mDAO.getStatus()


@app.get("/map/land-use")
async def getLandUse(pnu: str):
    url = (
        "https://api.vworld.kr/req/data?service=data&request=GetFeature&data=LT_C_UQ111"
        f"&attrFilter=pnu:=:{pnu}&columns=pnu,jibun,prpos_area_dstrc_nm,prpos_area_dstrc_cd,prpos_zone_nm,prpos_regn_nm"
        f"&key={VWORLD_KEY}&format=json&size=1"
    )
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            res = await client.get(url)
        features = res.json().get("response", {}).get("result", {}).get("featureCollection", {}).get("features", [])
        if not features:
            return {"용도지역명": "정보 없음", "level": 0, "color_bg": "#f5f5f5", "color_text": "#aaa"}
        props = features[0].get("properties", {})
        name = props.get("prpos_area_dstrc_nm", "") or "정보 없음"
        style = LAND_USE_COLORS.get(name, {"bg": "#f5f5f5", "text": "#666", "level": 1})
        return {"용도지역명": name, "용도지역코드": props.get("prpos_area_dstrc_cd", ""), "용도지구명": props.get("prpos_zone_nm", "") or None, "용도구역명": props.get("prpos_regn_nm", "") or None, "level": style["level"], "color_bg": style["bg"], "color_text": style["text"]}
    except Exception as e:
        return {"error": str(e), "용도지역명": "조회 실패", "level": 0, "color_bg": "#f5f5f5", "color_text": "#aaa"}


@app.get("/map/dong-centroids")
async def getDongCentroids(gu: str, dongs: str):
    dong_list = [d.strip() for d in dongs.split(",") if d.strip()]
    results = []
    async with httpx.AsyncClient(timeout=10) as client:
        for dong in dong_list:
            query = f"서울 {gu} {dong}"
            try:
                r = await client.get("https://dapi.kakao.com/v2/local/search/address.json", params={"query": query, "size": 1}, headers={"Authorization": f"KakaoAK {KAKAO_REST_KEY}"})
                docs = r.json().get("documents", [])
                if not docs:
                    r2 = await client.get("https://dapi.kakao.com/v2/local/search/keyword.json", params={"query": query, "size": 1}, headers={"Authorization": f"KakaoAK {KAKAO_REST_KEY}"})
                    docs = r2.json().get("documents", [])
                if docs:
                    results.append({"dong": dong, "lng": float(docs[0]["x"]), "lat": float(docs[0]["y"])})
            except Exception as e:
                logger.warning(f"[dong-centroids] {dong} 실패: {e}")
    return {"gu": gu, "count": len(results), "data": results}