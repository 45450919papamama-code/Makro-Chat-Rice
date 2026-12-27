"""
update.py — อัปเดตราคาข้าวตราฉัตร / ARO ของ Makro สาขาหาดใหญ่ (รหัสไปรษณีย์ 90110, สาขา 09) ลง data.json

  python3 update.py direct data.json          ดึงตรงจาก makro.pro
        ต้องเข้าได้ 2 โดเมน: www.makro.pro (หารายการสินค้า) และ
        marketplace.mango-prod.siammakro.cloud (ราคาของสาขา — ระบบเดียวกับที่หน้าเว็บ makro ใช้)
  python3 update.py rows rows.json data.json  ใช้ข้อมูลที่ดึงมาแล้ว
        (rows.json = [[productId, brand, brandEn, sku, title, price, originPrice, inventory, [[qty, price],...], storeCode, makroCode], ...])

ราคา (price) = ราคาตัวใหญ่ที่หน้าเว็บ makro แสดง (ถ้ามีราคาขั้นบันได = ราคาขั้นแรก), single = ราคาซื้อ 1 ถุง,
tiers = ราคาเมื่อซื้อครบจำนวน (เช่น ซื้อครบ 12 ถุง ถุงละ 398)
พิมพ์สรุปผลเป็น JSON บรรทัดสุดท้าย: {"ok":..,"count":..,"changes":[..]}
"""
import json, re, sys, unicodedata
from datetime import datetime, timezone, timedelta
from urllib.parse import quote

TZ = timezone(timedelta(hours=7))
BASE = "https://www.makro.pro"
GQL = "https://marketplace.mango-prod.siammakro.cloud/product/api/v1/graphql?apiVersion=20230109"
STORE, AFC = "09", ["406"]
SOURCE = "makro.pro สาขาหาดใหญ่ (90110) ราคาตามหน้าเว็บ"
QUERIES = ["ข้าวตราฉัตร", "ตราฉัตร ข้าวหอมผสม", "ตราฉัตร ข้าวหอมมะลิ", "ตราฉัตร ข้าวเหนียว", "ตราฉัตร พาเลท",
           "เอโร่ ข้าว", "เอโร่ ข้าวหอมมะลิ", "เอโร่ ข้าวหอม", "เอโร่ ข้าวกล้อง", "เอโร่ ข้าวเหนียว"]
GQL_QUERY = ('query products($ids: [String!]!, $storeCodes: [String!], $afcStoreCodes: [String!]) { products(ids: $ids, '
             'storeCodes: $storeCodes, afcStoreCodes: $afcStoreCodes, lang: "th", countryCode: "TH", isSalesCustomer: false, '
             'allowAlcohol: true, is3P: false, isSameDayAllowedForStore: true, isExpressDeliveryStore: false, userSegments: []) '
             '{ id title displayPrice originPrice totalInventory slabPrices { slabPriceTiers { priceInVat quantity } } '
             'variants { storeCode } } }')
NOT_RICE = ["ข้าวโพด", "แป้ง", "ซีเรียล", "โอ๊ต", "น้ำ", "ขนม", "คุกกี้", "ข้าวคั่ว", "กล่อง"]
TYPES = [("ปลายข้าว", ["ปลายข้าว"]), ("หอมมะลิ", ["หอมมะลิ"]), ("หอมปทุม / 80:20", ["ปทุม", "80%:20%", "80%20%"]),
         ("หอม 100%", ["ข้าวหอม100"]), ("หอมผสม", ["หอมผสม"]), ("ข้าวขาว", ["ข้าวขาว", "กข43"]),
         ("ข้าวเหนียว", ["ข้าวเหนียว"]), ("กล้อง / ไรซ์เบอร์รี่", ["ข้าวกล้อง", "ไรซ์เบอร์รี่"]), ("ข้าวญี่ปุ่น", ["ญี่ปุ่น"])]
SIZE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(กก\.?|กิโลกรัม|กิโล|kg|KG|Kg|กรัม|ก\.|g\b)")


def norm(s):
    return unicodedata.normalize("NFC", (s or "").replace("\u0e4d\u0e32", "\u0e33")).strip()


def is_rice(t):
    return "ข้าว" in t and not any(w in t for w in NOT_RICE)


def brand_of(title, brand="", brand_en=""):
    b, be = norm(brand), (brand_en or "").upper()
    if (b.startswith("ตราฉัตร") or be.startswith("ROYAL UMBRELLA") or title.startswith("ตราฉัตร")) and is_rice(title):
        return "chatra"
    if (be == "ARO" or b == "เอโร่" or title.startswith("เอโร่")) and is_rice(title):
        return "aro"
    return None


def size_kg(t):
    m = SIZE_RE.search(t)
    if not m:
        return None
    q = float(m.group(1).replace(",", "."))
    if m.group(2).lower() in ("กรัม", "ก.", "g"):
        q /= 1000
    x = re.search(r"[xX×]\s*(\d+)", t[m.end():])
    return round(q * int(x.group(1)), 3) if x else q


def rice_type(t):
    s = t.replace(" ", "")
    for label, words in TYPES:
        if any(w.replace(" ", "") in s for w in words):
            return label
    return "อื่น ๆ"


def from_rows(rows):
    out = {}
    for pid, brand, brand_en, sku, title, price, orig, inv, tiers, *rest in rows:
        t = norm(title)
        k = brand_of(t, brand, brand_en)
        if not k or price is None:
            continue
        tiers = sorted([[int(q), float(v)] for q, v in tiers or []])
        # ราคาหลัก = ราคาตัวใหญ่ที่หน้าเว็บ makro แสดง: ถ้ามีราคาขั้นบันได เว็บโชว์ราคาขั้นแรก (เช่น ซื้อ 12-17 ถุง)
        web = tiers[0][1] if tiers else float(price)
        out[pid] = {"id": pid, "k": k, "t": t, "size": size_kg(t), "price": web, "single": float(price),
                    "orig": float(max(orig or price, price)), "url": f"{BASE}/p/{sku}-{pid}", "type": rice_type(t),
                    "pallet": "พาเลท" in t, "stock": (inv or 0) > 0, "tiers": tiers, "promo": [],
                    "brand": (brand_en or brand or "").upper(), "code": str(rest[1]) if len(rest) > 1 and rest[1] else ""}
    return list(out.values())


def known_docs(data_path):
    """รายการสินค้าที่เคยเจอแล้วใน data.json — ใช้เมื่อหน้าค้นหาของ makro.pro เข้าไม่ได้"""
    try:
        prods = json.load(open(data_path, encoding="utf-8")).get("products", [])
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    docs = {}
    for p in prods:
        m = re.search(r"/p/([^/]+)-" + re.escape(p["id"]) + r"$", p.get("url", ""))
        be = "ROYAL UMBRELLA" if p["k"] == "chatra" else "ARO"
        docs[p["id"]] = {"productId": p["id"], "brand": "", "brandEn": be, "sku": m.group(1) if m else "",
                         "title": p["t"], "makroId": p.get("code", "")}
    return docs


def find_docs(s):
    build = re.search(r'"buildId"\s*:\s*"([^"]+)"', s.get(f"{BASE}/th", timeout=25).text).group(1)
    docs = {}
    for q in QUERIES:
        r = s.get(f"{BASE}/_next/data/{build}/th/c/search.json?q={quote(q)}&slug=search", timeout=25)
        r.raise_for_status()
        for h in r.json()["pageProps"]["initialSearchResult"]["hits"]:
            d = h["document"]
            if brand_of(norm(d.get("title")), d.get("brand"), d.get("brandEn")):
                docs[d["productId"]] = d
    return docs


def fetch_direct(data_path="data.json"):
    import requests
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36",
                      "Accept-Language": "th-TH,th;q=0.9"})
    s.cookies.set("selectedZipcodeSubDistrict", quote('{"zipCode":"90110","subdistrict":"Hat Yai"}'), domain=".makro.pro")
    docs = known_docs(data_path)
    try:  # หาสินค้าใหม่จากหน้าค้นหา ถ้าเข้าไม่ได้ก็ใช้รายการเดิมต่อ (ราคายังดึงจากระบบราคาสาขาได้)
        docs.update(find_docs(s))
    except Exception as e:
        print(f"หน้าค้นหา makro.pro ใช้ไม่ได้ ({type(e).__name__}) — ใช้รายการสินค้าเดิม {len(docs)} ตัว", file=sys.stderr)
    r = s.post(GQL, json={"operationName": "products", "query": GQL_QUERY,
                          "variables": {"ids": list(docs), "storeCodes": [STORE], "afcStoreCodes": AFC}},
               headers={"content-type": "application/json", "x-device-platform": "ios"}, timeout=30)
    r.raise_for_status()
    rows = []
    for p in r.json()["data"]["products"]:
        d = docs.get(p["id"], {})
        tiers = [[t["quantity"], t["priceInVat"]] for t in ((p.get("slabPrices") or {}).get("slabPriceTiers") or [])]
        rows.append([p["id"], d.get("brand"), d.get("brandEn"), d.get("sku"), p.get("title") or d.get("title"),
                     p.get("displayPrice"), p.get("originPrice"), p.get("totalInventory"), tiers, STORE, d.get("makroId")])
    return rows


def merge(items, data_path):
    try:
        data = json.load(open(data_path, encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        data = {"products": [], "history": {}}
    now = datetime.now(TZ)
    today = now.strftime("%Y-%m-%d")
    reset = data.get("source") != SOURCE  # เปลี่ยนสาขา -> เริ่มนับประวัติใหม่
    hist = {} if reset else data.get("history", {})
    prods = {} if reset else {p["id"]: p for p in data.get("products", [])}
    changes = []
    for r in items:
        r["seen"] = today
        h = hist.get(r["id"], [])
        e = [today, r["price"], r.get("single", r["price"]), r.get("tiers") or []]
        same = lambda a, c: (a[2:4] == c[2:4]) if len(a) >= 4 and len(c) >= 4 else a[1] == c[1]
        if h and h[-1][0] == today:
            h[-1] = e
            if len(h) > 1 and same(h[-2], e):
                h.pop()
        elif not h or not same(h[-1], e):
            if h:
                changes.append({"t": r["t"], "k": r["k"], "old": h[-1][1], "new": r["price"]})
            h.append(e)
        hist[r["id"]] = h
        prods[r["id"]] = r
    data.update(updated_at=now.isoformat(timespec="minutes"), source=SOURCE, store="สาขาหาดใหญ่ · รหัสไปรษณีย์ 90110",
                history=hist, products=sorted(prods.values(), key=lambda p: (p["k"], p["type"], p["size"] or 0)))
    json.dump(data, open(data_path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    # data.js = ข้อมูลชุดเดียวกัน สำหรับเปิด index.html ตรง ๆ จากเครื่อง (ดับเบิลคลิก) ได้
    import os
    js = os.path.join(os.path.dirname(os.path.abspath(data_path)), "data.js")
    with open(js, "w", encoding="utf-8") as f:
        f.write("window.MAKRO_DATA=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";")
    return changes


if __name__ == "__main__":
    mode = sys.argv[1]
    rows = fetch_direct(sys.argv[-1]) if mode == "direct" else json.load(open(sys.argv[2], encoding="utf-8"))
    items = from_rows(rows)
    n = {k: sum(1 for i in items if i["k"] == k) for k in ("chatra", "aro")}
    if n["chatra"] < 5 or n["aro"] < 5:
        print(json.dumps({"ok": False, "count": n, "error": "ได้สินค้าน้อยผิดปกติ ไม่บันทึก"}, ensure_ascii=False))
        sys.exit(1)
    ch = merge(items, sys.argv[-1])
    print(json.dumps({"ok": True, "count": n, "changes": ch}, ensure_ascii=False))
