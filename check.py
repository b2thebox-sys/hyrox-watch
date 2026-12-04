# -*- coding: utf-8 -*-
"""HYROX 인천 남자 오픈 싱글(Adaptive/KLOOK/PRO 제외) 잔여석을 1회 확인하고,
있으면 ntfy로 휴대폰 푸시를 보낸다. GitHub Actions에서 주기적으로 실행된다.

환경변수 NTFY_TOPIC : ntfy 구독 주제 이름 (필수)
         TEST=1     : 잔여석과 관계없이 테스트 알림 발송
"""
import json, os, re, sys, urllib.request

EVENT_ID = "6af6c35b8903d540419b3889"
URL = f"https://korea.hyrox.com/checkout/{EVENT_ID}"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
TOPIC = os.environ.get("NTFY_TOPIC", "").strip()


def push(title, msg, priority="urgent", tags="rotating_light"):
    if not TOPIC:
        print("NTFY_TOPIC 미설정 - 알림 생략"); return
    body = {"topic": TOPIC, "title": title, "message": msg,
            "priority": {"default": 3, "high": 4, "urgent": 5}[priority],
            "tags": [tags], "click": URL,
            "actions": [{"action": "view", "label": "구매 페이지 열기", "url": URL}]}
    req = urllib.request.Request(
        "https://ntfy.sh/", data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=15).read()
    print("푸시 발송:", msg)


def fetch_tickets():
    req = urllib.request.Request(URL, headers={"User-Agent": UA, "Accept-Language": "ko"})
    html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8")
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise RuntimeError("페이지 데이터 없음 (차단/점검 가능성)")
    return json.loads(m.group(1))["props"]["pageProps"]["event"]["tickets"]


def is_target(t):
    name = t.get("name", "").upper()
    key = (t.get("meta") or {}).get("competition_class_matching_key", "")
    return (key == "SOLO_OPEN_M" or "남성 오픈 싱글" in t.get("name", "")) \
        and "ADAPTIVE" not in name and "KLOOK" not in name and "PRO" not in name \
        and t.get("active", True)


def main():
    if os.environ.get("TEST") == "1":
        push("HYROX 감시 테스트", "알림이 정상적으로 도착했습니다 ✅", priority="default", tags="white_check_mark")
    targets = [t for t in fetch_tickets() if is_target(t)]
    if not targets:
        raise RuntimeError("감시 대상 티켓을 찾지 못함 (페이지 구조 변경?)")
    for t in targets:
        print(t["id"], t.get("v"), t["name"])
    avail = [t for t in targets if isinstance(t.get("v"), int) and t["v"] > 0]
    if avail:
        days = ", ".join(f"{t['name'].split('|')[-1].strip()} {t['v']}장" for t in avail)
        push("🚨 HYROX 남자 오픈 싱글 취소표!", f"{days} 잔여 — 지금 바로 결제하세요")
    else:
        print("매진 유지")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("확인 실패:", e)
        sys.exit(1)
