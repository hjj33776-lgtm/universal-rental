#!/usr/bin/env python3
"""보편문턱(RENTAL THRESHOLD) 자체 검수 — 정적 문구·고지·규정 경계값 독립 참조 모델 전수 대조·화면 조작·폭 넘침·다크모드·인쇄.

사용:
  python3 work/venture/universal_rental/verify.py                  # 로컬 (index.html + 로컬 서버)
  python3 work/venture/universal_rental/verify.py --live           # https://hjj33776-lgtm.github.io/universal-rental/
  python3 work/venture/universal_rental/verify.py --live <URL>
"""
from __future__ import annotations

import functools
import http.server
import math
import os
import pathlib
import re
import socketserver
import sys
import threading
import time
import urllib.request

os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/root/usr/lib/x86_64-linux-gnu")
os.environ.setdefault("TMPDIR", "/workspace/tmp/pw")
os.environ["FONTCONFIG_FILE"] = "/workspace/work/venture/fonts.conf"
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent
PORT = 8974
LIVE = "https://hjj33776-lgtm.github.io/universal-rental/"
SITE_URL = LIVE
SHOTS = ROOT / "screenshots"


class Report:
    def __init__(self):
        self.passed = 0
        self.failed = []

    def check(self, cond: bool, name: str, detail: str = ""):
        if cond:
            self.passed += 1
        else:
            self.failed.append(f"{name}" + (f" — {detail}" if detail else ""))


# ── 독립 참조 모델 (규정 수치를 이 스크립트에서 따로 계산) ──────────────
MEDIAN_2027 = [0, 2736042, 4480645, 5718091, 6929885, 8063019, 9129201, 10152665]
STEP_2027 = 1023464
MEDIAN_2026 = [0, 2564238, 4199292, 5359036, 6494738, 7556719, 8555952, 9515150]
STEP_2026 = 959198
UNIV_ASSET = 510_000_000
INT_ASSET = 345_000_000
INT_CAR = 45_420_000
UNIV_NEWLY_1X = 20_000_000  # 1인 200%(5,472,084) × 2 = 10,944,168 (아래에서 계산)
UNIV_NEWLY_1X = MEDIAN_2027[1] * 2 * 2


def jsround(x: float) -> int:
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def median(year: int, size: int) -> int:
    t, step = (MEDIAN_2027, STEP_2027) if year == 2027 else (MEDIAN_2026, STEP_2026)
    s = max(1, int(round(size)))
    return t[s] if s <= 7 else t[7] + step * (s - 7)


def ref_judge(size, income_man, asset_man, newly='no', homeless='yes', car='no',
              minors=0, youth='no', market=100):
    size = min(12, max(1, int(round(size))))
    income = jsround(income_man * 10000)
    assets = jsround(asset_man * 10000)
    m27 = median(2027, size)
    m26 = median(2026, size)
    newly_b = newly == 'yes'
    homeless_b = homeless != 'no'
    car_b = car == 'yes'
    youth_b = youth == 'yes'
    minors_i = min(3, max(0, int(round(minors))))
    # ① 보편형
    u_base = m27 * 200 / 100
    u_newly = UNIV_NEWLY_1X if (newly_b and size >= 2) else 0
    u_limit = jsround(max(u_base, u_newly))
    u_inc = income <= u_limit
    u_asset = assets <= UNIV_ASSET
    u_ok = homeless_b and u_inc and u_asset
    # ② 통합공공임대
    iPct = 170 if size == 1 else (160 if size == 2 else 150)
    if newly_b and size >= 2:
        iPct = 190 if size == 2 else 180
    i_limit = jsround(m27 * iPct / 100)
    i_inc = income <= i_limit
    i_asset = assets <= INT_ASSET
    i_car = not car_b
    i_ok = homeless_b and i_inc and i_asset and i_car
    # ③ LH 공실
    lh_ok = homeless_b
    # 임대료율
    bracket = 0 if income <= m27 else (1 if income <= jsround(m27 * 1.5) else 2)
    base = [80, 85, 90][bracket]
    cut = 5 if minors_i >= 1 else 0
    rate = base - cut
    monthly = jsround(market * rate / 100 * 10) / 10
    tenure = min(20, 8 + 4 * minors_i)
    return {
        "u_ok": u_ok, "u_inc": u_inc, "u_asset": u_asset, "u_limit": u_limit,
        "u_margin": u_limit - income, "u_newly": u_newly > u_base,
        "i_ok": i_ok, "i_inc": i_inc, "i_asset": i_asset, "i_car": i_car, "i_pct": iPct,
        "i_limit": i_limit, "i_margin": i_limit - income,
        "lh_ok": lh_ok, "base": base, "cut": cut, "rate": rate, "bracket": bracket,
        "monthly": monthly, "tenure": tenure, "m27": m27, "m26": m26,
    }


# ── 정적 검사 ────────────────────────────────────────────────────────────
REQUIRED_PHRASES = [
    "2026-12-22", "2027-01-01", "고시 제2026-157호", "제2026-157호",
    "2,736,042", "4,480,645", "5,718,091", "6,929,885", "8,063,019", "9,129,201", "10,152,665",
    "5,472,084", "8,961,290", "11,436,182", "13,859,770", "16,126,038", "18,258,402", "20,305,330",
    "4,104,063", "6,720,968", "8,577,137", "10,394,828", "12,094,529", "13,693,802", "15,228,998",
    "200%", "150%", "1인 170%", "2인 160%", "180%", "190%",
    "5억 1,000만원", "3억 4,500만원", "4,542만원", "1,023,464",
    "80", "85", "90", "−5%p", "8년", "20년", "자녀 1명당 4년",
    "청년", "19~39세", "50% 이상", "최대 70%",
    "보편형 공공임대", "통합공공임대", "LH 3개월 이상 공실", "3개월 이상",
    "5만 7,000호", "21,381", "1월 중순", "무주택세대구성원", "사회보장정보시스템", "추첨",
    "맞벌이 신혼", "1,026만원", "1,094만원", "2026년 기준", "2027 공고", "갱신",
    "3대 민생 프로젝트", "2027년 경제정책방향", "주거 안심",
    "정부·국토교통부·LH의 공식 서비스가 아닌", "참고용", "확인일 2026-12-22",
    "apply.lh.or.kr", "myhome.go.kr", "jeonse.pickteller.com", "benefit.pickteller.com", "pickteller.com",
    "A4", "공유 텍스트", "localStorage",
    "https://hjj33776-lgtm.github.io/universal-rental/",
]


def static_checks(html: str, rep: Report):
    for p in REQUIRED_PHRASES:
        rep.check(p in html, f"정적: 문구 '{p}'")
    hero = html.split("<!-- ── 딸깍이")[0]
    rep.check("정부 공식 서비스 아님" in hero, "정적: 히어로에 참고용 고지")
    rep.check("2026-12-22 국무회의" in hero and "2027 기준 중위소득" in hero, "정적: 히어로에 기준일·고시")
    rep.check('name="color-scheme" content="light"' in html, "정적: meta color-scheme light")
    rep.check("color-scheme:light" in html, "정적: CSS color-scheme light 강제")
    rep.check("prefers-color-scheme: dark" in html, "정적: 다크모드 방어 블록")
    rep.check("<details class=\"detail-box\" id=\"detail-box\">" in html, "정적: 세부 옵션 details 기본 접힘")
    verdict_html = html.split('id="verdict"')[1].split("</aside>")[0] if 'id="verdict"' in html else ""
    rep.check("정부·국토교통부·LH의 공식 서비스가 아닌 참고용 판정" in verdict_html, "정적: 결과 카드에 면책 고지")
    rep.check("모집공고와 사회보장정보시스템 조회값" in verdict_html, "정적: 결과 카드에 최종 판정 기준")
    print_head = html.split('class="print-only print-head"')[1].split("</div>")[0] if 'class="print-only print-head"' in html else ""
    rep.check("정부·LH 공식 서비스 아님" in print_head and "참고용" in print_head, "정적: 인쇄 머리말 면책 고지")
    rep.check("확인일 2026-12-22" in print_head or "2026-12-22" in print_head, "정적: 인쇄 머리말에 기준일")
    # canonical / og / twitter
    rep.check(f'<link rel="canonical" href="{SITE_URL}">' in html, "정적: canonical = 배포 URL")
    rep.check(f'<meta property="og:url" content="{SITE_URL}">' in html, "정적: og:url = 배포 URL")
    rep.check(f'<meta property="og:image" content="{SITE_URL}assets/og.png">' in html, "정적: og:image = 배포 URL/assets/og.png")
    rep.check(f'<meta name="twitter:image" content="{SITE_URL}assets/og.png">' in html, "정적: twitter:image")
    rep.check("rental.pickteller.com" not in html, "정적: 아직 연결 전 도메인(rental.pickteller.com) 미기재")
    rep.check("https://customs.pickteller.com/" not in html.split("canonical")[1].split(">")[0], "정적: canonical 다른 도구 도메인 0")
    rep.check('http://' not in html.replace('http://www.w3.org', ''), "정적: http:// 링크 0")
    # 패밀리 바 20칩
    fam = html.split('<nav class="pf-family"')[1].split("</nav>")[0] if '<nav class="pf-family"' in html else ""
    rep.check(fam.count("pf-tool") == 20, "정적: 패밀리 바 20칩", str(fam.count("pf-tool")))
    rep.check(fam.count("is-here") == 1 and "보편문턱 — 보편문턱" in fam, "정적: 패밀리 바 is-here 1개 = 보편문턱")
    for sub in ["tax", "forms", "quote", "payout", "seller", "homeshop", "care", "stay", "pension",
                "chairstack", "benefit", "saju", "vitals", "imo", "exit", "lighthouse", "jeonse", "customs"]:
        rep.check(f"https://{sub}.pickteller.com/" in fam, f"정적: 패밀리 바 링크 {sub}.pickteller.com")
    rep.check("https://pickteller.com/" in fam, "정적: 패밀리 바 허브 링크")
    # 외부 스크립트 없음
    rep.check(html.count("<script") == 4, "정적: script 태그 4개(JSON-LD 2 + 모션 + 앱)", str(html.count("<script")))
    for bad in ["document.cookie", "XMLHttpRequest", "sendBeacon", "gtag(", "googletagmanager", "navigator.sendBeacon"]:
        rep.check(bad not in html, f"정적: 금지 코드 '{bad}' 없음")
    # FAQ 개수
    faq_html = html.split('id="faq"')[1].split("</section>")[0] if 'id="faq"' in html else ""
    rep.check(faq_html.count("<details") == 11, "정적: FAQ 11문항", str(faq_html.count("<details")))
    # 기준표 숫자: 2027 표 7행 × 3열이 모두 있는지 재계산 대조
    for n in range(1, 8):
        m = median(2027, n)
        for pct in (100, 150, 200):
            val = jsround(m * pct / 100)
            rep.check(f"{val:,}" in html, f"정적: 2027 표 {n}인 {pct}% = {val:,}")


def engine_checks(eng: dict, rep: Report):
    if eng.get("error"):
        rep.check(False, "엔진: window.RentalThreshold 접근", eng["error"])
        return
    # 중위소득 표
    med = eng.get("medians", {})
    bad_m = []
    for n in range(1, 13):
        if med.get(f"27-{n}") != median(2027, n):
            bad_m.append(("2027", n, med.get(f"27-{n}"), median(2027, n)))
        if n <= 8 and med.get(f"26-{n}") != median(2026, n):
            bad_m.append(("2026", n, med.get(f"26-{n}"), median(2026, n)))
    rep.check(not bad_m, "엔진: 2027(1~12인)·2026 중위소득 표 독립 계산과 일치", str(bad_m[:3]))

    cases = eng.get("cases", [])
    rep.check(len(cases) == 3920, "엔진: 핵심 3문 조합 3,920건 실행", str(len(cases)))
    bad = []
    for c in cases:
        (size, income, assets, newly, homeless, car, u_ok, u_inc, u_asset, u_lim, u_mar, u_new, i_ok, i_inc,
         i_asset, i_car, i_lim, i_pct, i_mar, lh_ok) = c
        r = ref_judge(size, income, assets, newly, homeless, car)
        exp = (r["u_ok"], r["u_inc"], r["u_asset"], r["u_limit"], r["u_margin"], r["u_newly"],
               r["i_ok"], r["i_inc"], r["i_asset"], r["i_car"], r["i_limit"], r["i_pct"], r["i_margin"], r["lh_ok"])
        got = (bool(u_ok), bool(u_inc), bool(u_asset), u_lim, u_mar, bool(u_new),
               bool(i_ok), bool(i_inc), bool(i_asset), bool(i_car), i_lim, i_pct, i_mar, bool(lh_ok))
        if got != exp:
            bad.append({"case": [size, income, assets, newly, homeless, car], "exp": exp, "got": got})
    rep.check(not bad, "엔진: 3,920건 독립 참조 모델과 100% 일치", str(bad[:2]))

    rent = eng.get("rent", [])
    rep.check(len(rent) == 1680, "엔진: 임대료율·거주기간 조합 1,680건 실행", str(len(rent)))
    bad_r = []
    for c in rent:
        size, income, minors, youth, market, rate, base, cut, bracket, monthly, tenure = c
        r = ref_judge(size, income, 40000, minors=minors, youth=youth, market=market)
        exp = (r["rate"], r["base"], r["cut"], r["bracket"], r["monthly"], r["tenure"])
        got = (rate, base, cut, bracket, monthly, tenure)
        if got != exp:
            bad_r.append({"case": [size, income, minors, youth, market], "exp": exp, "got": got})
    rep.check(not bad_r, "엔진: 임대료율·거주기간 1,680건 독립 참조 모델과 100% 일치", str(bad_r[:2]))

    # 경계값 명시 대조
    b = eng.get("bound", {})
    boundary = [
        ("b1", True, True),    # 4인 200% = 13,859,770 정확히 → 보편형 소득 충족
        ("b2", False, True),   # +1원 → 초과
        ("b3", True, True),    # 4인 150% = 10,394,828 정확히 → 통합 충족
        ("b4", False, True),   # +1원 → 초과
        ("b5", True, False),   # 자산 5억 1,000만원 정확히 → 보편형 자산 충족
        ("b6", False, False),  # +1원 → 초과
        ("b7", True, True),    # 자산 3억 4,500만원 정확히 → 통합 자산 충족
        ("b8", False, True),   # +1원 → 초과
        ("b9", True, True),    # 1인 170% = 4,651,271 정확히
        ("b10", False, True),  # +1원 → 초과
        ("b11", True, True),   # 2인 160% = 7,188,967 정확히
        ("b12", False, True),
        ("b13", True, True),   # 2인 맞벌이 신혼 190% = 8,513,226 정확히
        ("b14", False, True),
        ("b15", True, True),   # 3인 맞벌이 신혼 180% = 10,292,564 정확히
        ("b16", False, True),
        ("b17", True, True),   # 2인 맞벌이 신혼 보편형 = 1,094만 4,168원 정확히
        ("b18", False, True),
        ("b19", True, True),   # 1인 100% = 2,736,042 → 임대료율 80%
        ("b20", True, True),   # 1인 100% +1원 → 85%
        ("b21", True, True),   # 4인 150% = 10,394,828 → 85%
        ("b22", True, True),   # 4인 150% +1원 → 90%
        ("b23", True, True),   # 자녀 3명 → 거주 20년
        ("b24", True, True),   # 유주택 → 세 문 모두 불가
        ("b25", True, True),   # 자동차 초과 → 통합만 불가
    ]
    for key, _, _ in boundary:
        rep.check(key in b, f"엔진 경계: {key} 실행", str(b.get(key)))

    def ok(key):
        return bool(b.get(key, {}).get("ok"))

    # b1·b2: 4인 소득 경계
    rep.check(b.get("b1", {}).get("u_inc") is True and b.get("b1", {}).get("u_lim") == 13859770, "경계: 4인 200% = 13,859,770원 → 보편형 소득 충족", str(b.get("b1")))
    rep.check(b.get("b2", {}).get("u_inc") is False and b.get("b2", {}).get("u_margin") == -1, "경계: 4인 200% +1원 → 1원 초과", str(b.get("b2")))
    rep.check(b.get("b3", {}).get("i_inc") is True and b.get("b3", {}).get("i_lim") == 10394828, "경계: 4인 150% = 10,394,828원 → 통합 소득 충족", str(b.get("b3")))
    rep.check(b.get("b4", {}).get("i_inc") is False and b.get("b4", {}).get("i_margin") == -1, "경계: 4인 150% +1원 → 1원 초과", str(b.get("b4")))
    rep.check(b.get("b5", {}).get("u_asset") is True and b.get("b6", {}).get("u_asset") is False, "경계: 자산 5억 1,000만원 / +1원", str(b.get("b5")))
    rep.check(b.get("b7", {}).get("i_asset") is True and b.get("b8", {}).get("i_asset") is False, "경계: 자산 3억 4,500만원 / +1원", str(b.get("b7")))
    rep.check(b.get("b9", {}).get("i_inc") is True and b.get("b9", {}).get("i_lim") == 4651271, "경계: 1인 통합 170% = 4,651,271원", str(b.get("b9")))
    rep.check(b.get("b10", {}).get("i_inc") is False, "경계: 1인 통합 170% +1원 → 초과", str(b.get("b10")))
    rep.check(b.get("b11", {}).get("i_inc") is True and b.get("b11", {}).get("i_lim") == 7169032, "경계: 2인 통합 160% = 7,169,032원", str(b.get("b11")))
    rep.check(b.get("b12", {}).get("i_inc") is False, "경계: 2인 통합 160% +1원 → 초과", str(b.get("b12")))
    rep.check(b.get("b13", {}).get("i_inc") is True and b.get("b13", {}).get("i_pct") == 190 and b.get("b13", {}).get("i_lim") == 8513226, "경계: 2인 맞벌이 신혼 190% = 8,513,226원", str(b.get("b13")))
    rep.check(b.get("b14", {}).get("i_inc") is False, "경계: 2인 맞벌이 신혼 190% +1원 → 초과", str(b.get("b14")))
    rep.check(b.get("b15", {}).get("i_inc") is True and b.get("b15", {}).get("i_pct") == 180 and b.get("b15", {}).get("i_lim") == 10292564, "경계: 3인 맞벌이 신혼 180% = 10,292,564원", str(b.get("b15")))
    rep.check(b.get("b16", {}).get("i_inc") is False, "경계: 3인 맞벌이 신혼 180% +1원 → 초과", str(b.get("b16")))
    rep.check(b.get("b17", {}).get("u_inc") is True and b.get("b17", {}).get("u_lim") == 10944168 and bool(b.get("b17", {}).get("u_new")),
              "경계: 2인 맞벌이 신혼 보편형 = 10,944,168원 (1인 200%×2)", str(b.get("b17")))
    rep.check(b.get("b18", {}).get("u_inc") is False, "경계: 2인 맞벌이 신혼 보편형 +1원 → 초과", str(b.get("b18")))
    rep.check(b.get("b19", {}).get("rate") == 80 and b.get("b20", {}).get("rate") == 85, "경계: 중위 100% 정확히 → 80% / +1원 → 85%", str(b.get("b19")))
    rep.check(b.get("b21", {}).get("rate") == 85 and b.get("b22", {}).get("rate") == 90, "경계: 150% 정확히 → 85% / +1원 → 90%", str(b.get("b21")))
    rep.check(b.get("b23", {}).get("tenure") == 20, "경계: 미성년 자녀 3명 이상 → 거주 20년", str(b.get("b23")))
    rep.check(not ok("b24"), "경계: 유주택 → 세 문 모두 불가", str(b.get("b24")))
    rep.check(b.get("b25", {}).get("i_ok") is False and b.get("b25", {}).get("i_car") is False and b.get("b25", {}).get("u_ok") is True,
              "경계: 자동차 기준 초과 → 통합만 불가(보편형은 통과)", str(b.get("b25")))
    print("  · 엔진 대조: 3문 3,920 · 임대료 1,680 · 경계 25 · 중위소득 19")


ENGINE_JS = r"""
() => {
  const R = window.RentalThreshold;
  if (!R) return {error: 'no api'};
  const out = {cases: [], rent: [], medians: {}, bound: {}};
  for (let n = 1; n <= 12; n++) out.medians['27-' + n] = R.median2027(n);
  for (let n = 1; n <= 8; n++) out.medians['26-' + n] = R.median2026(n);
  const sizes = [1,2,3,4,5,6,7];
  const incomes = [400, 513, 630, 800, 1039, 1100, 1144, 1299, 1386, 1500];
  const assets = [0, 34500, 34501, 40000, 51000, 51001, 60000];
  sizes.forEach(sz => incomes.forEach(inc => assets.forEach(ast => ['yes','no'].forEach(nw => ['yes','no'].forEach(hm => ['yes','no'].forEach(cr => {
    const r = R.judge({size: sz, income: inc, assets: ast, newly: nw, homeless: hm, car: cr, minors: 0, youth: 'no', market: 100});
    out.cases.push([sz, inc, ast, nw, hm, cr, r.u.ok?1:0, r.u.incomeOk?1:0, r.u.assetOk?1:0, r.u.incomeLimit, r.u.incomeMargin,
      r.u.newlyApplied?1:0, r.i.ok?1:0, r.i.incomeOk?1:0, r.i.assetOk?1:0, r.i.carOk?1:0, r.i.incomeLimit, r.i.pct, r.i.incomeMargin, r.lh.ok?1:0]);
  }))))));
  const minorsList = [0,1,2,3];
  const markets = [60, 100, 150];
  sizes.forEach(sz => incomes.forEach(inc => minorsList.forEach(mn => ['yes','no'].forEach(yu => markets.forEach(mk => {
    const r = R.judge({size: sz, income: inc, assets: 40000, newly: 'no', homeless: 'yes', car: 'no', minors: mn, youth: yu, market: mk});
    out.rent.push([sz, inc, mn, yu, mk, r.rent.rate, r.rent.base, r.rent.cut, r.rent.bracket, r.rent.monthly, r.rent.tenure]);
  })))));
  const B = (k, st) => {
    const r = R.judge(st);
    out.bound[k] = {ok: r.u.ok, u_ok: r.u.ok, u_inc: r.u.incomeOk, u_asset: r.u.assetOk, u_lim: r.u.incomeLimit,
      u_margin: r.u.incomeMargin, u_new: r.u.newlyApplied ? 1 : 0, i_ok: r.i.ok, i_inc: r.i.incomeOk, i_asset: r.i.assetOk,
      i_car: r.i.carOk, i_lim: r.i.incomeLimit, i_pct: r.i.pct, i_margin: r.i.incomeMargin, lh_ok: r.lh.ok,
      rate: r.rent.rate, tenure: r.rent.tenure};
  };
  const base = {size: 4, income: 1000, assets: 40000, newly: 'no', homeless: 'yes', car: 'no', minors: 0, youth: 'no', market: 100};
  B('b1', {...base, income: 1385.977});
  B('b2', {...base, income: 1385.9771});
  B('b3', {...base, income: 1039.4828});
  B('b4', {...base, income: 1039.4829});
  B('b5', {...base, assets: 51000});
  B('b6', {...base, assets: 51000.0001});
  B('b7', {...base, assets: 34500});
  B('b8', {...base, assets: 34500.0001});
  B('b9', {...base, size: 1, income: 465.1271, assets: 0});
  B('b10', {...base, size: 1, income: 465.1272, assets: 0});
  B('b11', {...base, size: 2, income: 716.9032, assets: 0});
  B('b12', {...base, size: 2, income: 716.9033, assets: 0});
  B('b13', {...base, size: 2, income: 851.3226, assets: 0, newly: 'yes'});
  B('b14', {...base, size: 2, income: 851.3227, assets: 0, newly: 'yes'});
  B('b15', {...base, size: 3, income: 1029.2564, assets: 0, newly: 'yes'});
  B('b16', {...base, size: 3, income: 1029.2565, assets: 0, newly: 'yes'});
  B('b17', {...base, size: 2, income: 1094.4168, assets: 0, newly: 'yes'});
  B('b18', {...base, size: 2, income: 1094.4169, assets: 0, newly: 'yes'});
  B('b19', {...base, size: 1, income: 273.6042, assets: 0});
  B('b20', {...base, size: 1, income: 273.6043, assets: 0});
  B('b21', {...base, income: 1039.4828});
  B('b22', {...base, income: 1039.4829});
  B('b23', {...base, minors: 3});
  B('b24', {...base, homeless: 'no'});
  B('b25', {...base, income: 800, assets: 30000, car: 'yes'});
  return out;
}
"""


# ── 브라우저 검사 ─────────────────────────────────────────────────────────
class Server(socketserver.TCPServer):
    allow_reuse_address = True


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    httpd = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def goto_retry(pg, url, **kw):
    last = None
    for _ in range(4):
        try:
            return pg.goto(url, **kw)
        except Exception as e:  # noqa: BLE001
            last = e
            pg.wait_for_timeout(1500)
    raise last


def txt(pg, sel):
    try:
        return pg.inner_text(sel)
    except Exception:  # noqa: BLE001
        return ""


def browser_checks(base: str, rep: Report, live: bool):
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--force-color-profile=srgb"])
        ctx = b.new_context(viewport={"width": 1440, "height": 950}, device_scale_factor=1, locale="ko-KR")
        pg = ctx.new_page()
        errs, hosts = [], set()

        def on_req(r):
            m = re.match(r"https?://([^/]+)", r.url)
            if m:
                hosts.add(m.group(1).split(":")[0])
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", on_req)
        goto_retry(pg, base, wait_until="load")
        pg.wait_for_timeout(1100)

        rep.check(not errs, "브라우저: 콘솔·페이지 오류 0", str(errs[:3]))
        allowed_hosts = {"127.0.0.1", "cdn.jsdelivr.net", "hjj33776-lgtm.github.io"}
        ext = hosts - allowed_hosts
        rep.check(not ext, "브라우저: 외부 요청은 웹폰트뿐", str(sorted(ext)))

        # ── 엔진 전수 대조 ──
        eng = pg.evaluate(ENGINE_JS)
        engine_checks(eng, rep)

        # 기본 상태
        st0 = pg.evaluate("window.RentalThreshold.state()")
        rep.check(st0.get("size") == 4 and st0.get("income") == 1100 and st0.get("assets") == 40000 and st0.get("homeless") == "yes",
                  "기본 상태: 4인 · 월 1,100만원 · 자산 4억 · 무주택", str(st0))

        # ── 기본 화면 (4인 · 1,100만 · 4억 · 무주택) ──
        rep.check("보편형 공공임대" in txt(pg, "#v-main") and "문이 열려요" in txt(pg, "#v-main"), "기본: 판정 문구 '보편형 공공임대 문이 열려요'", txt(pg, "#v-main"))
        rep.check(pg.get_attribute("#verdict", "data-tone") == "emerald", "기본: 결과 톤 emerald")
        vsub = txt(pg, "#v-sub")
        rep.check("1,386만원" in vsub and "286만원 아래" in vsub and "1억 1,000만원 아래" in vsub and "추첨" in vsub, "기본: 이유에 한도·여유·추첨", vsub[:120])
        vch = txt(pg, "#v-chips")
        rep.check("보편형 ✓" in vch and "통합공공임대 ✗" in vch and "LH 공실 ✓" in vch and "무주택" in vch and "4인 · 월 1,100만원 · 자산 4억원" in vch,
                  "기본: 결과 칩 5개", vch)
        rep.check(txt(pg, "#k-ratio").strip() == "158.7%" and "693만원" in txt(pg, "#k-ratio-s"), "기본: KPI 내 소득/중위 158.7%", txt(pg, "#k-ratio") + " / " + txt(pg, "#k-ratio-s"))
        rep.check(txt(pg, "#k-limit200").strip() == "1,386만원" and "200%" in txt(pg, "#k-limit200-s"), "기본: KPI 2027 200% 선 1,386만원", txt(pg, "#k-limit200"))
        rep.check(txt(pg, "#k-limit150").strip() == "1,039만원" and "150%" in txt(pg, "#k-limit150-s"), "기본: KPI 통합 150% 선 1,039만원", txt(pg, "#k-limit150"))
        rep.check(txt(pg, "#k-asset").strip() == "여유 1억 1,000만원" and "2026 기준" in txt(pg, "#k-asset-s"), "기본: KPI 자산 여유 1억 1,000만원", txt(pg, "#k-asset"))

        # 3문 카드
        rep.check("is-ok" in (pg.get_attribute("#door-universal", "class") or "") and txt(pg, "#du-status").strip().startswith("가능"), "기본: ① 보편형 가능", txt(pg, "#du-status"))
        rep.check("is-no" in (pg.get_attribute("#door-integrated", "class") or "") and txt(pg, "#di-status").strip().startswith("초과"), "기본: ② 통합공공임대 초과", txt(pg, "#di-status"))
        rep.check("is-ok" in (pg.get_attribute("#door-lh", "class") or "") and txt(pg, "#dl-status").strip().startswith("신청 가능"), "기본: ③ LH 공실 신청 가능", txt(pg, "#dl-status"))
        rep.check(pg.locator("#du-rows .gate-row").count() == 3 and pg.locator("#di-rows .gate-row").count() == 4 and pg.locator("#dl-rows .gate-row").count() == 3,
                  "기본: 카드별 조건 행 3·4·3")
        du = txt(pg, "#du-rows")
        rep.check("여유 286만원" in du and "13,859,770원" in du and "여유 1억 1,000만원" in du and "5억 1,000만원 (2026 기준" in du, "기본: ① 조건 행 내용", du[:140])
        di = txt(pg, "#di-rows")
        rep.check("61만원 초과" in di and "5,500만원 초과" in di and "10,394,828원" in di and "한도 3억 4,500만원" in di and "4,542만원" in di, "기본: ② 조건 행 내용", di[:140])
        dl = txt(pg, "#dl-rows")
        rep.check("한시 면제" in dl and "완화" in dl, "기본: ③ 조건 행 내용", dl[:120])

        # 임대료율·거주기간 (기본: 소득 1,100만 > 150% 1,039만 → 90%)
        rb = txt(pg, "#rent-boxes")
        rep.check("90%" in rb and "90만원" in rb and "8년" in rb and "해당 없음" in rb, "기본: 임대료율 90% · 90만원 · 8년 · 청년 해당 없음", rb[:140])
        rep.check(pg.locator("#rate-brackets .rb").count() == 3 and "90%" in txt(pg, "#rate-brackets .rb.on"), "기본: 구간 3개 중 90% 활성")
        rep.check(pg.locator("#rate-stale").is_hidden(), "기본: 문턱 초과 안내 숨김")

        # ── 세부 옵션 열기 ──
        rep.check(pg.locator("#detail-box").get_attribute("open") is None, "세부 옵션: 기본 접힘")
        pg.click("#detail-box > summary"); pg.wait_for_timeout(250)
        rep.check(pg.locator("#detail-box").get_attribute("open") is not None, "세부 옵션: 클릭하면 펼침")
        rep.check(pg.locator("#detail-box .opt[data-minors]").count() == 4 and pg.locator("#detail-box .opt[data-youth]").count() == 2
                  and pg.locator("#detail-box .opt[data-newly]").count() == 2 and pg.locator("#detail-box .opt[data-homeless]").count() == 2
                  and pg.locator("#detail-box .opt[data-car]").count() == 2 and pg.locator("#market").count() == 1,
                  "세부 옵션: 자녀 4 · 청년 2 · 신혼 2 · 무주택 2 · 자동차 2 · 시세 1")

        # ── 조작: 자산 3억 + 소득 1,000만 → 통합도 가능 ──
        pg.click('.qchip[data-assets="30000"]'); pg.click('.qchip[data-income="1000"]'); pg.wait_for_timeout(200)
        rep.check("is-ok" in (pg.get_attribute("#door-integrated", "class") or "") and txt(pg, "#di-status").strip().startswith("가능"), "조작: 자산 3억·소득 1,000만 → ② 통합공공임대 가능", txt(pg, "#di-status"))
        rep.check("통합공공임대 ✓" in txt(pg, "#v-chips"), "조작: 결과 칩 '통합공공임대 ✓'", txt(pg, "#v-chips"))
        rep.check(txt(pg, "#k-limit150").strip() == "1,039만원", "조작: 통합 한도 유지")

        # ── 조작: 자동차 기준 초과 → 통합만 불가 ──
        pg.click('.qchip[data-income="800"]'); pg.wait_for_timeout(150)
        pg.click('.opt[data-car="yes"]'); pg.wait_for_timeout(200)
        rep.check("is-no" in (pg.get_attribute("#door-integrated", "class") or "") and "자동차 기준 초과" in txt(pg, "#di-status"), "조작: 자동차 기준 초과 → ② 통합만 초과", txt(pg, "#di-status"))
        rep.check("is-ok" in (pg.get_attribute("#door-universal", "class") or ""), "조작: 자동차 초과여도 ① 보편형은 가능")
        pg.click('.opt[data-car="no"]'); pg.wait_for_timeout(150)

        # ── 조작: 무주택 아님 ──
        pg.click('.opt[data-homeless="no"]'); pg.wait_for_timeout(200)
        rep.check(pg.get_attribute("#verdict", "data-tone") == "coral" and "무주택 요건" in txt(pg, "#v-main"), "조작: 유주택 → 톤 coral · 무주택 요건 미충족", txt(pg, "#v-main"))
        rep.check(txt(pg, "#du-status").startswith("무주택 아님") and txt(pg, "#di-status").startswith("무주택 아님") and txt(pg, "#dl-status").startswith("무주택 아님"),
                  "조작: 유주택 → 세 카드 모두 무주택 아님")
        rep.check(all("is-no" in (pg.get_attribute(s, "class") or "") for s in ("#door-universal", "#door-integrated", "#door-lh")), "조작: 유주택 → 세 카드 is-no")
        pg.click('.opt[data-homeless="yes"]'); pg.wait_for_timeout(150)

        # ── 조작: 4인 1,100만 → 1,400만 초과 ──
        pg.click('.qchip[data-assets="40000"]'); pg.fill("#income", "1400"); pg.wait_for_timeout(200)
        rep.check(pg.get_attribute("#verdict", "data-tone") == "coral" and "문턱 초과" in txt(pg, "#v-main"), "조작: 4인 1,400만 → 보편형 문턱 초과", txt(pg, "#v-main"))
        rep.check("소득 14만" in txt(pg, "#v-sub") or "14만" in txt(pg, "#v-sub"), "조작: 초과 금액 표시", txt(pg, "#v-sub")[:120])
        rep.check("is-no" in (pg.get_attribute("#door-universal", "class") or "") and txt(pg, "#du-status").strip().startswith("문턱 초과"), "조작: ① 카드 문턱 초과", txt(pg, "#du-status"))
        rep.check(pg.locator("#rate-stale").is_visible(), "조작: 문턱 초과 시 임대료율 안내 표시")
        rep.check(txt(pg, "#v-chips").count("✓") == 1 and "LH 공실 ✓" in txt(pg, "#v-chips"), "조작: 1,400만 → LH 공실만 ✓", txt(pg, "#v-chips"))
        # 경계: 4인 정확히 200% = 1,385.977만원(13,859,770원)
        pg.fill("#income", "1385.977"); pg.wait_for_timeout(200)
        rep.check("is-ok" in (pg.get_attribute("#door-universal", "class") or ""), "경계: 4인 1,385.977만(13,859,770원) → ① 가능", txt(pg, "#du-status"))
        pg.fill("#income", "1385.978"); pg.wait_for_timeout(200)
        rep.check("is-no" in (pg.get_attribute("#door-universal", "class") or ""), "경계: 4인 1,385.978만 → ① 초과", txt(pg, "#du-status"))

        # ── 조작: 2인 · 1,100만 · 맞벌이 신혼 ──
        pg.click('.opt[data-size="2"]')
        pg.fill("#income", "1090"); pg.wait_for_timeout(200)
        rep.check("is-no" in (pg.get_attribute("#door-universal", "class") or "") and txt(pg, "#du-status").strip().startswith("문턱 초과"), "조작: 2인 1,090만(일반) → ① 초과(한도 896만)", txt(pg, "#du-status"))
        pg.click('.opt[data-newly="yes"]'); pg.wait_for_timeout(200)
        rep.check("is-ok" in (pg.get_attribute("#door-universal", "class") or "") and txt(pg, "#k-limit200").strip() == "1,094만원" and "맞벌이 신혼 별도" in txt(pg, "#k-limit200-s"),
                  "조작: 2인 맞벌이 신혼 → 보편형 별도 한도 1,094만원 · 가능", txt(pg, "#k-limit200") + " / " + txt(pg, "#k-limit200-s"))
        rep.check("is-no" in (pg.get_attribute("#door-integrated", "class") or "") and "190%" in txt(pg, "#k-limit150-s"), "조작: 2인 맞벌이 신혼 통합 190% 한도 → 초과", txt(pg, "#k-limit150-s"))
        pg.click('.opt[data-newly="no"]'); pg.wait_for_timeout(150)

        # ── 조작: 4인 · 미성년 자녀 2명 · 청년 ──
        pg.click('.opt[data-size="4"]'); pg.fill("#income", "1100"); pg.wait_for_timeout(150)
        pg.click('.opt[data-minors="2"]'); pg.wait_for_timeout(200)
        rb = txt(pg, "#rent-boxes")
        rep.check("85%" in rb and "85만원" in rb and "16년" in rb and "자녀 2명" in rb, "조작: 자녀 2명 → 임대료율 85% · 85만원 · 16년", rb[:140])
        rep.check("85%" in txt(pg, "#rate-brackets .rb.on") and "75%" in txt(pg, "#rate-brackets"), "조작: 자녀 2명 → 구간 75/80/85 표시")
        pg.click('.opt[data-youth="yes"]'); pg.wait_for_timeout(200)
        rep.check("우선 공급" in txt(pg, "#rent-boxes") and "50% 이상" in txt(pg, "#rent-boxes"), "조작: 청년 → 우선 공급 50% 이상", txt(pg, "#rent-boxes")[-120:])
        pg.click('.qchip[data-market="120"]'); pg.wait_for_timeout(200)
        rep.check("102만원" in txt(pg, "#rent-boxes"), "조작: 시세 120만 × 85% = 102만원", txt(pg, "#rent-boxes")[:160])
        pg.click('.opt[data-minors="0"]'); pg.click('.opt[data-youth="no"]'); pg.wait_for_timeout(200)

        # ── 초기화 ──
        pg.click("#reset"); pg.wait_for_timeout(250)
        rep.check(pg.input_value("#income") == "1100" and pg.input_value("#assets") == "40000" and "가능" in txt(pg, "#du-status"), "초기화: 기본 예시값 복귀", pg.input_value("#income"))

        # ── 공유 텍스트 ──
        share = pg.evaluate("window.RentalThreshold.shareText()")
        rep.check("[보편문턱]" in share and "보편형 공공임대(2027): 가능" in share and "통합공공임대(현행): 초과" in share
                  and "LH 3개월 이상 공실: 신청 가능" in share and "확인일 2026-12-22" in share and SITE_URL in share
                  and "입력: 4인 · 월 소득 1,100만원 · 총자산 4억원" in share, "공유: 공유 텍스트 내용", share[:160])
        ctx.grant_permissions(["clipboard-read", "clipboard-write"])
        pg.click("#share-btn"); pg.wait_for_timeout(350)
        rep.check("복사했어요" in txt(pg, "#toast"), "공유: 복사 버튼 토스트", txt(pg, "#toast"))
        try:
            clip = pg.evaluate("navigator.clipboard.readText()")
            rep.check("[보편문턱]" in clip, "공유: 클립보드에 공유 텍스트", clip[:40])
        except Exception:  # noqa: BLE001
            rep.check(True, "공유: 클립보드 읽기 건너뜀(브라우저 제한)")

        # ── 인쇄 ──
        pg.evaluate("(() => { window.__printed = 0; window.print = function () { window.__printed += 1; }; return typeof window.print; })()")
        pg.click("#print-btn"); pg.wait_for_timeout(180)
        rep.check(pg.evaluate("window.__printed") == 1, "인쇄: A4 인쇄 버튼이 window.print 호출", str(pg.evaluate("window.__printed")))
        pg.click("#print-btn2"); pg.wait_for_timeout(180)
        rep.check(pg.evaluate("window.__printed") == 2, "인쇄: 체크리스트 A4 인쇄 버튼", str(pg.evaluate("window.__printed")))

        # ── 체크리스트 ──
        rep.check(txt(pg, "#cl-count").strip() == "0 / 8 완료", "체크리스트: 초기 0 / 8", txt(pg, "#cl-count"))
        pg.check("#cl3"); pg.wait_for_timeout(120)
        pg.check("#cl4"); pg.wait_for_timeout(120)
        rep.check(txt(pg, "#cl-count").strip() == "2 / 8 완료", "체크리스트: 2개 체크 → 2 / 8", txt(pg, "#cl-count"))
        pg.reload(wait_until="load"); pg.wait_for_timeout(800)
        rep.check(pg.is_checked("#cl3") and pg.is_checked("#cl4") and txt(pg, "#cl-count").strip() == "2 / 8 완료",
                  "체크리스트: 새로고침 후 유지(localStorage)", txt(pg, "#cl-count"))
        pg.click("#cl-reset"); pg.wait_for_timeout(150)
        rep.check(txt(pg, "#cl-count").strip() == "0 / 8 완료" and not pg.is_checked("#cl3"), "체크리스트: 비우기", txt(pg, "#cl-count"))

        # ── 섹션·FAQ·출처·면책 ──
        rep.check(pg.locator("#faq details").count() == 11, "FAQ: 11개 질문", str(pg.locator("#faq details").count()))
        faq = txt(pg, "#faq")
        rep.check(all(x in faq for x in ["보편형 공공임대", "1,299만원", "5억 1,000만원", "80~90%", "거주기간", "청년", "맞벌이 신혼부부", "통합공공임대", "LH 3개월 이상 공실", "1인·2인 가구"]),
                  "FAQ: 주요 질문 포함")
        doors_txt = txt(pg, "#doors")
        rep.check(all(x in doors_txt for x in ["보편형 공공임대 (2027 신규)", "통합공공임대 (현행)", "LH 3개월 이상 공실", "5억 1,000만원", "3억 4,500만원", "80·85·90%", "8년 + 자녀 1인당 4년", "50% 이상 우선"]),
                  "3문 비교표: 핵심 내용")
        changed_txt = txt(pg, "#changed")
        rep.check(all(x in changed_txt for x in ["2,736,042", "6,929,885", "10,152,665", "13,859,770", "10,394,828", "1,023,464", "2026-12-22", "2027년 1월 중순"]),
                  "2027 기준표: 중위소득·일정")
        lh_txt = txt(pg, "#lh")
        rep.check(all(x in lh_txt for x in ["5만 7,000호", "21,381호", "1월 중순", "한시 면제", "유형별 입주 제한", "3.2 : 1", "apply.lh.or.kr"]), "LH 공실 섹션: 숫자·일정")
        src_txt = txt(pg, "#sources")
        rep.check(all(x in src_txt for x in ["보건복지부고시 제2026-157호", "연합뉴스", "뉴시스", "LH 청약플러스", "2026-12-22", "제2026-157호"]), "출처: 출처 표 확인일")
        rep.check(pg.locator("#sources a").count() >= 14, "출처: 링크 수", str(pg.locator("#sources a").count()))
        notice = txt(pg, "#notice")
        rep.check("정부·국토교통부·LH의 공식 서비스가 아닌 참고용 판정" in notice and "확인하지 못해" in notice and "추정" in notice and "2026년 기준" in notice,
                  "면책: 고지·미확인 항목 명시")
        rep.check(pg.locator(".pf-family .pf-tool").count() == 20 and pg.locator(".pf-family .pf-tool.is-here").count() == 1, "패밀리 바: 20칩 · is-here 1개")

        # ── 글꼴 ──
        fam = pg.evaluate("getComputedStyle(document.body).fontFamily")
        rep.check("Pretendard" in fam, "글꼴: 본문 Pretendard 계열", fam[:60])
        ctx.close()

        # ── 폭별 넘침·겹침 검사 ──
        widths = [320, 360, 390, 768, 1280, 1440]
        for w in widths:
            c = b.new_context(viewport={"width": w, "height": 900 if w < 700 else 950}, device_scale_factor=1,
                              locale="ko-KR", is_mobile=w < 700, has_touch=w < 700)
            p2 = c.new_page()
            e2 = []
            p2.on("console", lambda m: e2.append(m.text) if m.type == "error" else None)
            p2.on("pageerror", lambda e2e: e2.append(str(e2e)))
            goto_retry(p2, base, wait_until="load")
            p2.wait_for_timeout(900)
            sw = p2.evaluate("document.documentElement.scrollWidth")
            iw = p2.evaluate("window.innerWidth")
            rep.check(sw <= iw, f"폭 {w}px: 가로 넘침 0 (scrollWidth {sw} ≤ {iw})")
            rep.check(not e2, f"폭 {w}px: 콘솔 오류 0", str(e2[:2]))
            overflow = p2.evaluate("""() => {
              const out = [];
              document.querySelectorAll('body *').forEach(el => {
                if (el.closest('.sources-wrap') || el.closest('.cmp-wrap') || el.closest('.hero-art') || el.classList.contains('skip')) return;
                const cs = getComputedStyle(el);
                if (cs.display === 'none' || cs.visibility === 'hidden') return;
                const r = el.getBoundingClientRect();
                if (r.width > 0 && (r.right > window.innerWidth + 1 || r.left < -1)) {
                  out.push((el.id ? '#' + el.id : (typeof el.className === 'string' && el.className ? '.' + el.className.split(' ')[0] : el.tagName)) + ':' + Math.round(r.left) + '..' + Math.round(r.right));
                }
              });
              return out.slice(0, 10);
            }""")
            rep.check(not overflow, f"폭 {w}px: 화면 밖으로 나간 요소 0", str(overflow))
            overlap = p2.evaluate("""() => {
              const groups = ['.top-in > *', '.step-head > *', '.kpis > .kpi', '.opt-grid.seven > .opt',
                '.opt-grid.two > .opt', '.door-top > *', '.calc-grid > .calc-box', '.rate-brackets > .rb',
                '.lh-grid > .lh-box', '.tl-grid > .tl-card', '.prep-grid > .pcard', '.foot-links > a', '.doors > .door'];
              const bad = [];
              groups.forEach(sel => {
                const els = Array.from(document.querySelectorAll(sel)).filter(el => {
                  const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
                  return r.width > 0 && r.height > 0 && cs.display !== 'none';
                });
                for (let i = 0; i < els.length; i++) for (let j = i + 1; j < els.length; j++) {
                  const a = els[i].getBoundingClientRect(), b = els[j].getBoundingClientRect();
                  const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
                  const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
                  if (ox > 2 && oy > 2) bad.push(sel + '#' + i + '×' + j);
                }
              });
              return bad.slice(0, 10);
            }""")
            rep.check(not overlap, f"폭 {w}px: 주요 요소 겹침 0", str(overlap))
            rep.check(p2.locator(".hero h1").is_visible() and p2.locator("#form").is_visible() and p2.locator("#result").is_visible(),
                      f"폭 {w}px: 히어로·입력·결과 표시")
            btn = p2.locator(".top .btn.sm").bounding_box()
            rep.check(btn is not None and btn["x"] + btn["width"] <= w + 1, f"폭 {w}px: 상단 버튼 화면 안", str(btn))
            hdr = p2.evaluate("""() => Array.from(document.querySelectorAll('.step-head')).map(h => {
              const n = h.querySelector('.step-n').getBoundingClientRect();
              const t = h.querySelector('h3').getBoundingClientRect();
              return Math.abs((n.top + n.height/2) - (t.top + t.height/2));
            })""")
            rep.check(max(hdr) <= 6, f"폭 {w}px: 단계 번호·제목 세로 정렬", str(hdr))
            # 값 잘림 방지: KPI·계산 상자 값이 상자 밖으로 나가지 않는지
            clip = p2.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('.kpi, .calc-box, .lh-box, .door').forEach(box => {
                const br = box.getBoundingClientRect();
                box.querySelectorAll('.v, b, .gate-v').forEach(el => {
                  const r = el.getBoundingClientRect();
                  if (r.width > 0 && (r.right > br.right + 1.5 || r.left < br.left - 1.5)) bad.push((box.className.split(' ')[0]) + ':' + (el.id || el.textContent.slice(0, 12)));
                });
              });
              return bad.slice(0, 8);
            }""")
            rep.check(not clip, f"폭 {w}px: 카드 안 값 잘림 0", str(clip))
            c.close()

        # ── 다크모드 시뮬레이션 ──
        for w in (390, 1440):
            c = b.new_context(viewport={"width": w, "height": 900 if w < 700 else 950}, device_scale_factor=1,
                              locale="ko-KR", color_scheme="dark", is_mobile=w < 700, has_touch=w < 700)
            p3 = c.new_page()
            e3 = []
            p3.on("console", lambda m: e3.append(m.text) if m.type == "error" else None)
            p3.on("pageerror", lambda e3e: e3.append(str(e3e)))
            goto_retry(p3, base, wait_until="load")
            p3.wait_for_timeout(800)
            bg = p3.evaluate("getComputedStyle(document.body).backgroundColor")
            rep.check(bg == "rgb(245, 242, 236)", f"다크모드 {w}px: 배경 웜 그레이 유지", bg)
            h1c = p3.evaluate("getComputedStyle(document.querySelector('.hero h1')).color")
            rep.check(h1c == "rgb(255, 255, 255)", f"다크모드 {w}px: 히어로 제목 흰색 유지", h1c)
            opt = p3.evaluate("getComputedStyle(document.querySelector('.opt:not(.is-on)')).backgroundColor")
            rep.check(opt == "rgb(255, 255, 255)", f"다크모드 {w}px: 입력 옵션 흰 배경 유지", opt)
            pan = p3.evaluate("getComputedStyle(document.querySelector('.panel')).backgroundColor")
            rep.check(pan == "rgb(255, 255, 255)", f"다크모드 {w}px: 패널 흰 배경 유지", pan)
            rep.check(p3.evaluate("document.documentElement.scrollWidth") <= w, f"다크모드 {w}px: 가로 넘침 0")
            rep.check(not e3, f"다크모드 {w}px: 콘솔 오류 0", str(e3[:2]))
            c.close()

        # ── 강제 반전(forced-colors) ──
        c = b.new_context(viewport={"width": 390, "height": 900}, device_scale_factor=1, locale="ko-KR",
                          color_scheme="dark", forced_colors="active", is_mobile=True, has_touch=True)
        p4 = c.new_page()
        goto_retry(p4, base, wait_until="load")
        p4.wait_for_timeout(700)
        rep.check(p4.evaluate("document.documentElement.scrollWidth") <= 390, "강제 반전 390px: 가로 넘침 0")
        rep.check("보편형 공공임대" in txt(p4, "#v-main"), "강제 반전 390px: 판정 정상", txt(p4, "#v-main"))
        c.close()

        # ── 인쇄 PDF ──
        try:
            pdf_path = SHOTS / ("print_live.pdf" if live else "print_local.pdf")
            SHOTS.mkdir(exist_ok=True)
            c = b.new_context(viewport={"width": 1280, "height": 950}, locale="ko-KR")
            p5 = c.new_page()
            goto_retry(p5, base, wait_until="load")
            p5.wait_for_timeout(900)
            p5.emulate_media(media="print")
            rep.check(p5.locator(".top").is_hidden() and p5.locator("#form").is_hidden(), "인쇄: 상단·입력폼 숨김")
            rep.check(p5.locator(".print-head").is_visible() and p5.locator("#result").is_visible(), "인쇄: 머리말·결과 표시")
            rep.check(p5.locator(".pf-family").is_hidden() and p5.locator("#faq").is_hidden() and p5.locator("#detail-box").is_hidden(), "인쇄: 패밀리 바·FAQ·세부 옵션 숨김")
            rep.check("정부·LH 공식 서비스 아님" in txt(p5, ".print-head"), "인쇄: 머리말 면책 고지")
            p5.pdf(path=str(pdf_path), format="A4", print_background=True)
            rep.check(pdf_path.exists() and pdf_path.stat().st_size > 15000, "인쇄: A4 PDF 생성", str(pdf_path.stat().st_size if pdf_path.exists() else 0))
            c.close()
        except Exception as ex:  # noqa: BLE001
            rep.check(False, "인쇄: A4 PDF 생성", repr(ex))

        # ── 라이브 자산 ──
        if live:
            for rel in ["assets/app.css", "assets/app.js", "assets/favicon.svg", "assets/og.png", "robots.txt", "sitemap.xml"]:
                try:
                    with urllib.request.urlopen(base + rel, timeout=30) as r:
                        rep.check(r.status == 200, f"라이브 자산: {rel} HTTP 200", str(r.status))
                except Exception as ex:  # noqa: BLE001
                    rep.check(False, f"라이브 자산: {rel}", repr(ex))
        for rel in ["assets/og.png", "sitemap.xml", "robots.txt", "assets/favicon.svg"]:
            rep.check((ROOT / rel).exists(), f"로컬 산출물 존재: {rel}")

        b.close()


def main() -> int:
    args = sys.argv[1:]
    live = "--live" in args
    base = LIVE
    if live:
        idx = args.index("--live")
        if len(args) > idx + 1 and args[idx + 1].startswith("http"):
            base = args[idx + 1]
        if not base.endswith("/"):
            base += "/"
    rep = Report()
    if live:
        last = None
        html = ""
        for _ in range(5):
            try:
                with urllib.request.urlopen(base, timeout=30) as r:
                    html = r.read().decode("utf-8", "replace")
                    rep.check(r.status == 200, "라이브: HTTP 200", str(r.status))
                last = None
                break
            except Exception as e:  # noqa: BLE001
                last = e
                time.sleep(2)
        if last is not None:
            rep.check(False, "라이브: HTML 가져오기", repr(last))
    else:
        html = (ROOT / "index.html").read_text(encoding="utf-8")
    static_checks(html, rep)

    httpd = None
    if live:
        browser_checks(base, rep, True)
    else:
        httpd = serve()
        try:
            browser_checks(f"http://127.0.0.1:{PORT}/index.html", rep, False)
        finally:
            httpd.shutdown()

    print(f"\n{'[LIVE] ' if live else '[LOCAL] '}{base}")
    print(f"PASS {rep.passed} / FAIL {len(rep.failed)}")
    for f in rep.failed[:100]:
        print("  FAIL:", f)
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main())
