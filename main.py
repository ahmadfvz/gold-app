import time
import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Gold price feed", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict this to your app's domain.
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

FEEDS = [
    "https://call1.tgju.org/ajax.json",
    "https://call3.tgju.org/ajax.json",
]
CACHE_SECONDS = 12
_cache = {"at": 0.0, "data": None}

def number(item, key):
    try:
        value = float(item[key]["p"].replace(",", ""))
        if value <= 0:
            raise ValueError()
        return value
    except Exception:
        raise ValueError(f"Missing or invalid TGJU symbol: {key}")

def fetch_feed():
    last_error = None
    for base in FEEDS:
        try:
            response = requests.get(
                base,
                params={"_": str(time.time_ns())},
                headers={"User-Agent": "Mozilla/5.0 Gold-price-dashboard/1.0", "Referer": "https://www.tgju.org/"},
                timeout=12,
            )
            response.raise_for_status()
            payload = response.json()
            current = payload.get("current", {})
            # TGJU quotes Iranian rial instruments in rial; convert to toman.
            usd_toman = number(current, "price_dollar_rl") / 10
            gold18_toman = number(current, "geram18") / 10
            mesghal_toman = number(current, "mesghal") / 10
            ounce_usd = number(current, "ons")
            # This symbol is published as toman by current community symbol maps.
            usdt_toman = number(current, "crypto-tether-toman")
            return {
                "usd_toman": usd_toman,
                "usdt_toman": usdt_toman,
                "gold18_toman": gold18_toman,
                "mesghal_toman": mesghal_toman,
                "ounce_usd": ounce_usd,
                "source": "TGJU",
                "source_timestamp": {
                    "usd": current.get("price_dollar_rl", {}).get("ts"),
                    "usdt": current.get("crypto-tether-toman", {}).get("ts"),
                    "gold18": current.get("geram18", {}).get("ts"),
                    "mesghal": current.get("mesghal", {}).get("ts"),
                    "ounce": current.get("ons", {}).get("ts"),
                },
                "fetched_at": int(time.time()),
            }
        except Exception as exc:
            last_error = str(exc)
    raise RuntimeError(last_error or "TGJU feed unavailable")

@app.get("/api/prices")
def prices():
    now = time.time()
    if _cache["data"] and now - _cache["at"] < CACHE_SECONDS:
        return _cache["data"]
    try:
        data = fetch_feed()
        _cache.update(at=now, data=data)
        return data
    except Exception as exc:
        # Never silently substitute fabricated or stale values.
        raise HTTPException(status_code=502, detail=f"TGJU data unavailable: {exc}")

@app.get("/health")
def health():
    return {"ok": True}
