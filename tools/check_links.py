"""ตรวจลิงก์ affiliate บน Landing Page (index.html) ว่ายังใช้งานได้

ทำอะไร: อ่านรายการ PRODUCTS ใน index.html แล้วเปิดลิงก์สั้น s.shopee.co.th
ทีละลิงก์ (ไม่ตามต่อ ไม่เปิดหน้าสินค้า) ดูว่ายัง redirect ไปโดเมน Shopee อยู่ไหม
ไม่ดึงข้อมูลหน้าสินค้า ไม่เลี่ยงระบบกันบอท ถ้า Shopee ตอบ 403/429 จะรายงานว่า "ตรวจไม่ได้"

ผล: ตาราง Markdown ใน GitHub Step Summary (ถ้ามี) และ stdout
exit code 1 เมื่อมีลิงก์เสียอย่างน้อย 1 ลิงก์ (ให้ GitHub แจ้งเตือนทางอีเมล)
"""
import os
import re
import sys
import time
import urllib.error
import urllib.request

ITEM_RE = re.compile(r'code:"(N\d+)".*?url:"([^"]*)"', re.S)
ID_RE = re.compile(r"(?:product/|opaanlp/|-i\.)(\d+)[/.](\d+)")
UA = "khatkhongnalong-link-check/1.0"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


opener = urllib.request.build_opener(NoRedirect)


def check(url):
    """คืน (สถานะ, รายละเอียด)  สถานะ: ok | broken | unknown"""
    if not url.startswith("https://s.shopee.co.th/"):
        return "broken", "ไม่ใช่ลิงก์ affiliate s.shopee.co.th"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        resp = opener.open(req, timeout=20)
        code, loc = resp.status, resp.headers.get("Location", "")
    except urllib.error.HTTPError as e:
        code, loc = e.code, e.headers.get("Location", "")
    except Exception as e:  # เครือข่ายล่ม ฯลฯ
        return "unknown", f"เชื่อมต่อไม่ได้: {type(e).__name__}"
    if code in (301, 302, 303, 307, 308):
        if re.match(r"https://([a-z0-9-]+\.)*shopee\.co\.th(/|$)", loc):
            m = ID_RE.search(loc)
            ids = f"shop {m.group(1)} · item {m.group(2)}" if m else loc.split("?")[0][:80]
            return "ok", f"{code} → {ids}"
        return "broken", f"{code} → ปลายทางไม่ใช่ Shopee: {loc[:80]}"
    if code in (403, 429):
        return "unknown", f"{code} Shopee ไม่ให้ตรวจอัตโนมัติ ให้กดเช็กเองจากมือถือ"
    if code == 404:
        return "broken", "404 ลิงก์ไม่มีแล้ว"
    return "unknown", f"ตอบ {code} (ไม่ใช่ redirect)"


def parse(html):
    block = html.split("const PRODUCTS", 1)[-1].split("];", 1)[0]
    return ITEM_RE.findall(block)


def main(index):
    items = parse(open(index, encoding="utf-8").read())
    if not items:
        print("ไม่พบรายการ PRODUCTS ใน", index)
        return 2
    icon = {"ok": "✅", "broken": "❌", "unknown": "⚠️"}
    rows, broken = [], 0
    for code, url in items:
        status, detail = check(url)
        broken += status == "broken"
        rows.append(f"| {code} | {icon[status]} | {url} | {detail} |")
        time.sleep(2)  # เว้นจังหวะ ไม่ยิงถี่
    out = "\n".join([
        f"## ตรวจลิงก์ Landing Page ({len(items)} รหัส · เสีย {broken})",
        "",
        "| รหัส | ผล | ลิงก์ | รายละเอียด |",
        "|---|---|---|---|",
        *rows,
        "",
        "✅ ใช้ได้ · ❌ เสีย ต้องสร้างลิงก์ใหม่ · ⚠️ ตรวจอัตโนมัติไม่ได้ ให้กดเช็กเอง",
        "หมายเหตุ: ตรวจแค่ว่าลิงก์สั้นยังพาไป Shopee ไม่ได้ตรวจว่าสินค้าหมดหรือราคาเปลี่ยน",
    ])
    print(out)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(out + "\n")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "index.html"))
