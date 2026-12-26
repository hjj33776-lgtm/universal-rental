#!/usr/bin/env python3
"""보편문턱(RENTAL THRESHOLD) 빌드 — index.src.html + assets + 공방 공통 레이어 → index.html.

사용: python3 work/venture/universal_rental/build.py
"""
from __future__ import annotations

import datetime
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import pf_mate as M  # noqa: E402
from brand_marks import mark  # noqa: E402

# 커스텀 도메인(rental.pickteller.com) — 카페24 CNAME + GitHub Pages custom domain + Enforce HTTPS.
SITE_URL = "https://rental.pickteller.com/"
HERE = "rental"

# 딸깍공방 패밀리 바 23칩(22개 도구 + 허브) — 2026-12-24 20개 사이트 전부 21칩으로 통일.
TOOLS = [
    ("tax", "환급시계", "tax", "TAXCLOCK"),
    ("forms", "서식자판기", "forms", "FORMS"),
    ("quote", "견적방패", "quote", "QUOTE SHIELD"),
    ("payout", "정산저울", "payout", "PAYOUT SCALE"),
    ("seller", "팔면얼마", "seller", "SELLER FEE"),
    ("homeshop", "진짜총액", "homeshop", "REAL PRICE"),
    ("care", "효도영수증", "care", "CARE BENEFIT"),
    ("stay", "요양갈림길", "stay", "CARE FORK"),
    ("pension", "연금 출발선", "pension", "PENSION START"),
    ("chairstack", "ChairStack", "chairstack", "DENTAL STACK"),
    ("lens", "혜택돋보기", "benefit", "BENEFIT LENS"),
    ("saju", "팔자나침반", "saju", "PALJA COMPASS"),
    ("vitals", "건강계기판", "vitals", "VITALS GAUGE"),
    ("imo", "이모딱지", "imo", "IMO DDAKJI"),
    ("exit", "퇴사나침반", "exit", "EXIT COMPASS"),
    ("lighthouse", "간병등대", "lighthouse", "CARE LIGHTHOUSE"),
    ("jeonse", "전세문턱", "jeonse", "JEONSE THRESHOLD"),
    ("customs", "직구통관체크", "customs", "CUSTOMS PASS"),
    ("rental", "보편문턱", "rental", "RENTAL THRESHOLD"),
    ("alba", "알바보험돋보기", "alba", "ALBA INSURANCE"),
    ("relocate", "이전수당", "move", "RELOCATE BENEFIT"),
    ("implant", "임플란트 문턱", "implant", "IMPLANT GATE"),
    ("hub", "딸깍공방", "pickteller.com", "PICKTELLER LAB"),
]

MATE_LINE = ("가구원 수·월 소득·총자산 세 가지만 넣으면 <b>보편형 공공임대 · 통합공공임대 · "
             "LH 3개월 이상 공실</b> 세 문을 바로 판정해 줄게요! 임대료율·거주기간도 계산해 드려요")
MATE_NOTE = ("2026-12-22 국무회의 「2027년 경제정책방향」·「3대 민생 프로젝트(주거 안심)」, "
             "보건복지부고시 제2026-157호(2027 기준 중위소득), LH 청약플러스 통합공공임대 입주자격 안내 기준이에요. "
             "자산 기준 5억 1,000만원·3억 4,500만원은 <b>2026년 기준</b>이라 2027년 공고에서 갱신될 수 있어요. "
             "정부·LH 공식 서비스가 아닌 참고용 판정이에요.")
MATE_WORDS = [
    ("기준 중위소득", "전체 가구를 소득 순으로 줄 세웠을 때 가운데 가구의 소득. 보건복지부가 매년 고시해요. "
                     "2027년 4인 기준 월 <b>6,929,885원</b>이에요(고시 제2026-157호)."),
    ("보편형 공공임대", "2027년 새로 도입되는 공공임대. 통합공공임대보다 소득·자산 기준을 완화해 중산층까지 대상으로 넓혔어요. "
                      "2027년 <b>3만 가구</b>, 2030년까지 19만 3천 가구를 공급해요."),
    ("통합공공임대", "기존 공공임대 유형. 일반공급 소득 <b>150% 이하</b>(1인 170%·2인 160%), 총자산 <b>3억 4,500만원 이하</b>"
                  "(2026년 기준), 최대 30년 거주할 수 있어요."),
    ("무주택세대구성원", "신청자를 포함해 세대원 전원이 주택을 소유하지 않은 상태. 보편형·통합공공임대의 기본 요건이고, "
                      "LH 공실은 <b>무주택자</b>가 대상이에요."),
    ("총자산", "부동산 + 자동차 + 금융자산 + 일반자산 − 부채. 세대원 전원을 합산하고 "
              "<b>사회보장정보시스템 조회값</b>으로 판정해요."),
    ("200%·150% 선", "기준 중위소득의 200%·150% 금액이에요. 보편형은 <b>200% 이하</b>, "
                    "통합공공임대 일반공급은 <b>150% 이하</b>(1인 170%·2인 160%)예요."),
    ("임대료율", "시세 대비 부담하는 월 임대료 비율. 보편형은 소득 구간에 따라 <b>80·85·90%</b>이고, "
               "미성년 자녀가 있으면 5%포인트 낮춰요."),
    ("−5%p (자녀 인하)", "미성년 자녀를 양육하면 임대료율을 5%포인트 내려요. 80→75%, 85→80%, 90→85%. "
                       "입주 후 자녀를 낳아도 자녀가 성년이 될 때까지 적용돼요."),
    ("거주기간 8+4×자녀", "보편형 기본 <b>8년</b>. 미성년 자녀 1명당 4년씩 늘어나 최대 <b>20년</b>(자녀 3명 이상)이에요."),
    ("청년 우선 50%", "보편형 전체 물량의 <b>50% 이상</b>을 만 19~39세 청년에게 우선 공급해요. "
                    "지자체 최대 70%, 청년전용타운은 100%예요."),
    ("맞벌이 신혼 별도 기준", "부부가 모두 소득이 있는 신혼부부에게 1인 가구 기준의 <b>2배 수준</b>"
                           "(2026년 기준 1,026만원)을 적용해요. 2027년 환산 시 약 1,094만원 추정이에요."),
    ("LH 3개월 이상 공실", "3개월 넘게 비어 있는 LH 공적임대주택. 2026년 9월 기준 전국 <b>5만 7,000호</b>"
                        "(수도권 21,381호)이고, 무주택자면 소득·자산 기준을 한시 면제해요."),
    ("사회보장정보시스템", "정부가 소득·재산을 조회하는 시스템. 세대원 전원의 금융정보 제공 동의가 필요하고, "
                        "내가 적은 값이 아니라 <b>조회값</b>으로 판정해요."),
    ("추첨", "보편형은 추첨으로 입주자를 뽑아요. 조건을 충족해도 <b>입주가 보장되지 않아요</b>."),
]


def family_bar(indent: str = "    ") -> str:
    rows = [f'{indent}<nav class="pf-family" aria-label="딸깍공방 무료 도구">']
    for key, name, sub, en in TOOLS:
        if key == HERE:
            rows.append(f'{indent}  <a class="pf-tool is-here" aria-current="page" href="./" title="{name} — 보편문턱">')
        elif key == "hub":
            rows.append(f'{indent}  <a class="pf-tool" target="_blank" rel="noopener" href="https://pickteller.com/" title="딸깍공방 — pickteller.com">')
        else:
            rows.append(f'{indent}  <a class="pf-tool" target="_blank" rel="noopener" href="https://{sub}.pickteller.com/" title="{name} — {sub}.pickteller.com">')
        rows.append(f'{indent}    <span class="pf-mark" aria-hidden="true">{mark(key, 30, suffix="nav")}</span>')
        rows.append(f'{indent}    <span class="pf-txt"><b>{name}</b><i>{en}</i></span>')
        rows.append(f"{indent}  </a>")
    rows.append(f"{indent}</nav>")
    return "\n".join(rows)


def main() -> int:
    src = (ROOT / "index.src.html").read_text(encoding="utf-8")
    css = (ROOT / "assets" / "app.css").read_text(encoding="utf-8")
    js = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")
    mate = M.guide(MATE_LINE, note=MATE_NOTE, c1="#0E8F82", c2="#6FE0CE", sfx="js") + "\n" + \
        M.words(MATE_WORDS, sfx="js", c1="#0E8F82", lead="어려운 용어 14개를 한 줄로 풀었습니다.")
    out = src
    out = out.replace("__SITE_URL__", SITE_URL)
    out = out.replace("__APP_CSS__", css)
    out = out.replace("__PF_MATE_CSS__", M.CSS)
    out = out.replace("__PF_MOTION__", M.MOTION_JS)
    out = out.replace("__APP_JS__", js)
    out = out.replace("<!--PF_MATE-->", '<div class="pf-mate-wrap no-print">\n' + mate + "\n</div>")
    out = out.replace("<!--PF_BRAND_MARK-->", mark(HERE, 34, suffix="hd"))
    out = out.replace("<!--PF_FAMILY-->", family_bar())
    for ph in ("__APP_CSS__", "__APP_JS__", "<!--PF_MATE-->", "<!--PF_FAMILY-->", "<!--PF_BRAND_MARK-->",
               "__PF_MATE_CSS__", "__SITE_URL__"):
        if ph in out:
            raise SystemExit(f"자리표시자 남음: {ph}")
    (ROOT / "index.html").write_text(out, encoding="utf-8")

    # 파비콘은 고유 마크에서 생성(40x40).
    fav = mark(HERE, 40, suffix="fv")
    (ROOT / "assets" / "favicon.svg").write_text(fav, encoding="utf-8")

    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}sitemap.xml\n", encoding="utf-8")
    today = datetime.date.today().isoformat()
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'  <url>\n    <loc>{SITE_URL}</loc>\n    <lastmod>{today}</lastmod>\n'
        '    <changefreq>weekly</changefreq>\n    <priority>1.0</priority>\n  </url>\n</urlset>\n',
        encoding="utf-8")
    (ROOT / ".nojekyll").write_text("", encoding="utf-8")
    (ROOT / "CNAME").write_text("rental.pickteller.com\n", encoding="utf-8")
    print(f"index.html {len(out)/1024:.1f}KB · 패밀리 칩 {len(TOOLS)}개 · 용어 {len(MATE_WORDS)}개 · SITE_URL {SITE_URL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
