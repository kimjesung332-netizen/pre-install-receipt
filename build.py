#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build.py — 「깔기 전 청구서」 정적 사이트 생성기 (SSG)

  data/*.json + assets/*  →  dist/**
  · 외부 의존성 없음 (Python 3.9+ 표준 라이브러리만). 결과는 결정적이다.
  · 모든 페이지를 빈 루트 없이 완전한 HTML로 미리 렌더한다.
  · 내부 링크·자산은 페이지 깊이에 맞춘 상대 경로라 GitHub Pages 하위 경로에서도 열린다.
  · SITE_URL 환경변수를 주면 canonical·og:url·og:image·sitemap 이 절대 주소가 된다.
        SITE_URL=https://your-domain python3 build.py

실행:  python3 scripts/build_data.py && python3 build.py
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
ASSETS_DIR = APP_DIR / "assets"
DIST_DIR = APP_DIR / "dist"

SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")
SITE_NAME = "깔기 전 청구서"
OG_IMAGE = "/assets/og-image.png"

STAMP_CLS = {"truly_free": "stamp--free", "free_with_ads": "stamp--ads", "freemium": "stamp--pay"}
STAMP_TEXT = {"truly_free": "완전 무료", "free_with_ads": "광고 있음", "freemium": "청구 주의"}
TYPE_LABEL = {"truly_free": "완전 무료", "free_with_ads": "무료 + 광고", "freemium": "부분 무료"}
SCHEMA_APP_CATEGORY = {
    "software-ai-assistants": "UtilitiesApplication",
    "software-finance-budgeting": "FinanceApplication",
    "software-education-languages": "EducationApplication",
    "software-health-fitness": "HealthApplication",
    "software-health-meditation": "HealthApplication",
    "software-creative-photo": "MultimediaApplication",
    "software-productivity-notes": "ProductivityApplication",
    "software-productivity-storage": "UtilitiesApplication",
}

RECEIPT_ICON = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="square" aria-hidden="true"><path d="M5 3h14v18l-2.3-1.6L14.4 21 12 19.4 9.6 21 7.3 19.4 5 21V3z"/>'
    '<path d="M8.5 8h7M8.5 11.5h7M8.5 15h4.5"/></svg>'
)
SEARCH_ICON = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="square" aria-hidden="true">'
    '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/></svg>'
)


# ---------------------------------------------------------------------------
# 기본 도구
# ---------------------------------------------------------------------------

def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def krw(n, dash: str = "—") -> str:
    if n is None:
        return dash
    return "₩" + format(int(round(n)), ",")


def compact_num(n) -> str:
    return format(int(n), ",")


def pct_str(n, total) -> str:
    if not total:
        return "0%"
    return f"{n / total * 100:.1f}%"


def load_json(path: Path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def safe_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def tear_svg(pos: str) -> str:
    if pos == "top":
        d = "M0 9 " + " ".join(f"L{x + 5} 0 L{x + 10} 9" for x in range(0, 400, 10)) + " Z"
    else:
        d = "M0 0 " + " ".join(f"L{x + 5} 9 L{x + 10} 0" for x in range(0, 400, 10)) + " Z"
    return (f'<svg class="receipt-tear" viewBox="0 0 400 9" preserveAspectRatio="none" aria-hidden="true">'
            f'<path d="{d}"/></svg>')


def receipt(inner: str, extra_cls: str = "") -> str:
    cls = ("receipt " + extra_cls).strip()
    return (f'<div class="{cls}">{tear_svg("top")}'
            f'<div class="receipt-body">{inner}</div>'
            f'{tear_svg("bottom")}</div>')


def site_path_of(out_rel: str) -> str:
    """dist 기준 상대 경로 → 사이트 경로 (/app/chatgpt/ 등)."""
    if out_rel == "index.html":
        return "/"
    if out_rel.endswith("/index.html"):
        return "/" + out_rel[: -len("index.html")]
    return "/" + out_rel


def abs_url(site_path: str) -> str:
    return (SITE_URL + site_path) if SITE_URL else site_path


def canonical_for(out_rel: str) -> str:
    sp = site_path_of(out_rel)
    if SITE_URL:
        return SITE_URL + sp
    # 배포 도메인을 모를 때는 루트 기준 경로. 페이지마다 달라 유일하고,
    # SITE_URL=https://도메인 으로 다시 빌드하면 절대 주소가 된다.
    return sp


def og_image_for(depth: int) -> str:
    if SITE_URL:
        return SITE_URL + OG_IMAGE
    return OG_IMAGE


def clean_quote(q: str) -> str:
    s = (q or "").strip()
    s = s.replace("**", "")
    if s.startswith("|"):
        cells = [c.strip() for c in s.strip("|").split("|") if c.strip()]
        s = " — ".join(cells)
    s = re.sub(r"^\s*[-*•]\s*", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def source_links(text: str) -> str:
    """'https://a · https://b' 또는 단일 URL 문자열 → 링크 목록."""
    parts = [p.strip() for p in re.split(r"\s*·\s*", text or "") if p.strip()]
    out = []
    for p in parts:
        if p.startswith("http"):
            out.append(f'<a href="{esc(p)}" target="_blank" rel="noopener">{esc(p)}</a>')
        else:
            out.append(esc(p))
    return " · ".join(out)


def ts_kst(iso: str) -> str:
    """2026-12-19T15:27Z → 2026-12-20 00:27 KST"""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})", iso or "")
    if not m:
        return ""
    from datetime import datetime, timedelta
    try:
        dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)))
        dt += timedelta(hours=9)
        return dt.strftime("%Y-%m-%d %H:%M KST")
    except ValueError:
        return ""


def response_date_kst(claim_date: str) -> tuple[str, str]:
    """'2026-12-20 측정 주(응답 2026-12-19T15:27Z)' → (측정 주, 응답 시각 KST)"""
    week = "2026-12-20"
    m = re.search(r"(\d{4}-\d{2}-\d{2})\s*측정\s*주", claim_date or "")
    if m:
        week = m.group(1)
    t = re.search(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})", claim_date or "")
    return week, (ts_kst(t.group(1)) if t else "")


# ---------------------------------------------------------------------------
# 데이터 적재
# ---------------------------------------------------------------------------

META = load_json(DATA_DIR / "snapshot_meta.json")
APPS_DOC = load_json(DATA_DIR / "apps.json")
CATS_DOC = load_json(DATA_DIR / "categories.json")
QS_DOC = load_json(DATA_DIR / "questions.json")
CONF_DOC = load_json(DATA_DIR / "conflicts.json")
FIND = load_json(DATA_DIR / "findings.json")

WEEK = META["measurement_week"]
WEEK_LABEL = META.get("week_label") or WEEK
ISSUE_NO = WEEK_LABEL.replace("주", "").strip()
METH = META["methodology_version"]
CHECKED_AT = META["pricing"]["checked_at"]
FX = META["pricing"]["fx"]
APPS = APPS_DOC["apps"]
CATS = CATS_DOC["categories"]
APPS_BY_ID = {a["id"]: a for a in APPS}
CATS_BY_KEY = {c["key"]: c for c in CATS}
CATS_BY_SLUG = {c["slug"]: c for c in CATS}
CAT_ORDER = {c["key"]: i for i, c in enumerate(CATS)}
CONFLICTS_VERIFIED = CONF_DOC["verified"]
CONFLICTS_MODEL = CONF_DOC["cross_model"]
N_COLLISIONS = len(CONFLICTS_VERIFIED)
N_MODEL_CONFLICTS = len(CONFLICTS_MODEL)
N_REV = sum(1 for c in CONFLICTS_VERIFIED if c.get("direction") == "reverse")
N_FWD = N_COLLISIONS - N_REV


def _collision_week() -> str:
    weeks = []
    for c in CONFLICTS_VERIFIED:
        m = re.search(r"(\d{4}-\d{2}-\d{2})\s*측정", (c.get("ai_claim") or {}).get("date", ""))
        if m:
            weeks.append(m.group(1))
    return max(weeks) if weeks else WEEK


COLLISION_WEEK = _collision_week()

# 기본 정렬: 1년(월간×12) 높은순 → 같으면 이름순
APPS_SORTED = sorted(APPS, key=lambda a: (-(a["annual_cost_krw_monthly_billing"] or 0), a["name"]))
APP_INDEX = {a["id"]: i + 1 for i, a in enumerate(APPS_SORTED)}


def catalog_json() -> str:
    items = []
    for a in APPS:
        free_alt = next((x for x in APPS if x["category_key"] == a["category_key"]
                         and x["billing_type"] == "truly_free" and x["id"] != a["id"]), None)
        items.append({
            "id": a["id"], "name": a["name"], "cat": CATS_BY_KEY[a["category_key"]]["slug"],
            "catLabel": a["category_label"], "type": a["billing_type"],
            "typeLabel": TYPE_LABEL[a["billing_type"]],
            "m": a["annual_cost_krw_monthly_billing"] or 0,
            "y": a["annual_cost_krw_yearly_billing"],
            "trialDays": a.get("trial_days") or 0,
            "cancelUrl": a.get("cancel_url") or "",
            "freeAlt": free_alt["id"] if free_alt else None,
            "freeAltName": free_alt["name"] if free_alt else None,
        })
    return safe_json({"week": WEEK, "apps": items})


CATALOG_JSON = catalog_json()


# ---------------------------------------------------------------------------
# 공통 껍데기 (head · topline · masthead · footer · cartbar)
# ---------------------------------------------------------------------------

def head_html(*, title: str, desc: str, out_rel: str, depth: int, og_type: str = "website",
              jsonld: list | None = None, og_title: str | None = None) -> str:
    R = "../" * depth
    canonical = canonical_for(out_rel)
    og_image = og_image_for(depth)
    og_title = og_title or title
    lds = ""
    for obj in (jsonld or []):
        lds += f'<script type="application/ld+json">{safe_json(obj)}</script>\n'
    return f'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="theme-color" content="#F7F5F0">
<meta name="author" content="깔기 전 청구서">
<meta property="og:type" content="{esc(og_type)}">
<meta property="og:site_name" content="{esc(SITE_NAME)}">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{esc(og_title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(og_image)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="깔기 전 청구서 — AI가 무료라던 앱, 1년 청구서는 얼마인가">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(og_title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{esc(og_image)}">
<link rel="icon" href="{R}assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="{R}assets/style.css">
{lds}</head>
'''


def masthead_html(depth: int, active: str) -> str:
    R = "../" * depth
    H = R if depth else "./"
    def nav(href, label, key, extra=""):
        cur = ' aria-current="page"' if key == active else ''
        return f'<a href="{href}"{cur}>{label}{extra}</a>'
    return f'''<div class="topline"><div class="wrap"><span>{WEEK_LABEL} · {WEEK} 측정 · 출처: GenRank.com</span><span class="tl-r">가격 {CHECKED_AT} 확인 · 환율 2026-12-24 한국은행 · 방법론 v{METH}</span></div></div>
<header class="masthead">
  <div class="wrap">
    <a class="brand" href="{H}">{RECEIPT_ICON}<span>깔기 전 청구서</span></a>
    <nav class="nav" aria-label="주요 메뉴">
      {nav(H + "#ledger", "앱 30개", "ledger")}
      {nav(H + "#categories", "용도별", "categories")}
      {nav(R + "conflicts/", "무료 말 대조관", "conflicts")}
      {nav(R + "receipt/", "내 청구서", "receipt", ' <span class="nav-count" data-count="0">0</span>')}
      {nav(R + "methodology/", "검증 기준", "methodology")}
    </nav>
    <a class="src-link" href="https://www.genrank.com/ko-kr" target="_blank" rel="noopener">출처: GenRank.com</a>
  </div>
</header>
'''


def footer_html(depth: int) -> str:
    R = "../" * depth
    H = R if depth else "./"
    run = META["genrank"]["latest_completed_run"]
    q_done = f'{compact_num(run["questions_completed"])}/{compact_num(run["questions_total"])}문항' if run.get("questions_total") else ""
    return f'''<footer class="site-foot">
  <div class="wrap">
    <div class="foot-grid">
      <div>
        <div class="foot-brand">{RECEIPT_ICON}<span>깔기 전 청구서</span></div>
        <p class="foot-lede">AI가 “무료”라던 앱의 1년 청구서를 공식 가격표로 다시 계산합니다. 체험 종료 3일 전에 캘린더가 울리게 해 두세요.</p>
        <p class="foot-status"><span class="dot" aria-hidden="true"></span>측정 주 {WEEK} · completed {q_done} · GenRank.com API v2.13.1 · 방법론 v{METH}</p>
      </div>
      <div class="foot-col">
        <h4>청구서</h4>
        <ul>
          <li><a href="{H}#ledger">앱 30개 1년 청구서</a></li>
          <li><a href="{H}#categories">용도별 8개</a></li>
          <li><a href="{R}conflicts/">무료 말 대조관</a></li>
          <li><a href="{R}receipt/">내 2027 청구서</a></li>
        </ul>
      </div>
      <div class="foot-col">
        <h4>자료</h4>
        <ul>
          <li><a href="{R}methodology/">검증 기준·환율</a></li>
          <li><a href="{R}methodology/#refresh">API 갱신 구조</a></li>
          <li><a href="https://www.genrank.com/ko-kr" target="_blank" rel="noopener">GenRank.com ↗</a></li>
          <li><a href="https://www.genrank.com/methodology" target="_blank" rel="noopener">GenRank 방법론 ↗</a></li>
        </ul>
      </div>
    </div>
    <div class="foot-legal">
      <p><strong>출처: GenRank.com</strong> — 질문·답변·언급 수치는 GenRank.com 공개 API v2({WEEK} 측정 주, {WEEK_LABEL}, 방법론 v{METH})에서 받아 저장한 응답으로 계산했습니다. GenRank 점수는 AI가 브랜드를 언급한 횟수와 위치를 잰 값으로, 제품의 품질이나 판매 순위가 아닙니다. AI 답변 원문은 각 AI 서비스가 만든 것이며 GenRank.com의 의견이 아닙니다.</p>
      <p>가격·무료 한도·해지 경로는 {CHECKED_AT} 각 서비스의 공식 가격·도움말 페이지 또는 한국 App Store 인앱 목록에서 확인했습니다. 달러·유로 금액은 한국은행 2026-12-24 매매기준율(USD 1 = ₩1,338.20 · EUR 1 = ₩1,428.39)로 환산한 값이며 해외 결제·부가세는 별도입니다. 실제 결제 금액은 앱의 결제 화면에서 확인하세요.</p>
      <p class="foot-fine">GenRank.com 개발·영상 공모전 2027 개발 트랙 출품작 · 참가번호 0760 · 상태 화면 시연: <a href="?demo=empty">빈 결과</a> · <a href="?demo=slow">지연</a> · <a href="?demo=error">오류</a></p>
    </div>
  </div>
</footer>
'''


def cartbar_html(depth: int) -> str:
    R = "../" * depth
    return f'''<div class="cartbar" id="cartbar" aria-hidden="true" aria-live="polite">
  <div class="wrap">
    <div class="cartbar-info"><span class="cartbar-lbl">내 청구서</span><b id="cartbar-text">0개 앱 · 1년 ₩0</b></div>
    <a class="btn btn--paper btn--sm" href="{R}receipt/">청구서 보기 →</a>
  </div>
</div>
'''


def shell(*, out_rel: str, depth: int, active: str, content: str, title: str, desc: str,
          og_type: str = "website", jsonld: list | None = None) -> str:
    R = "../" * depth
    return (
        head_html(title=title, desc=desc, out_rel=out_rel, depth=depth, og_type=og_type, jsonld=jsonld)
        + f'<body>\n<a class="sr-only" href="#main">본문으로 건너뛰기</a>\n'
        + '<div class="status-banner" id="status-banner" role="status" hidden></div>\n'
        + masthead_html(depth, active)
        + '<main id="main">\n' + content + '\n</main>\n'
        + footer_html(depth)
        + cartbar_html(depth)
        + f'<script type="application/json" id="gbc-catalog">{CATALOG_JSON}</script>\n'
        + f'<script src="{R}assets/app.js" defer></script>\n</body>\n</html>\n'
    )


def breadcrumb_ld(depth: int, trail: list[tuple[str, str]]) -> dict:
    items = []
    for i, (name, rel) in enumerate(trail):
        items.append({"@type": "ListItem", "position": i + 1, "name": name,
                      "item": abs_url("/" + rel) if rel else abs_url("/")})
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}


# ---------------------------------------------------------------------------
# 앱 줄 (첫 화면 원장 · 용도별 비교표 공용)
# ---------------------------------------------------------------------------

def app_haystack(a) -> str:
    parts = [a["name"], a.get("name_ko") or "", a["category_label"], a.get("terms") or "",
             TYPE_LABEL[a["billing_type"]], STAMP_TEXT[a["billing_type"]], a.get("free_short") or "",
             a.get("one_liner") or "", a.get("question_text") or "", "AI 충돌" if a["has_conflict"] else ""]
    return " ".join(parts).lower()


def line_item_html(a, idx: int, R: str) -> str:
    g = a["genrank"]
    monthly = a["annual_cost_krw_monthly_billing"] or 0
    yearly = a["annual_cost_krw_yearly_billing"]
    is_zero = monthly == 0
    stamps = f'<span class="stamp {STAMP_CLS[a["billing_type"]]}">{STAMP_TEXT[a["billing_type"]]}</span>'
    if a["has_conflict"]:
        stamps += '<span class="stamp stamp--conflict">AI 충돌</span>'
    if yearly is None:
        y_html = '<span class="li-lbl">연간</span><b class="is-none">연간 상품 없음</b>'
    else:
        y_html = f'<span class="li-lbl">연간</span><b>{krw(yearly)}</b>'
    if is_zero:
        y_html += f'<span class="li-sub">{"구독 없음" if a["billing_type"] == "truly_free" else "정기 구독 없음"}</span>'
    ai_line = ""
    if g["free_only_answers"] > 0:
        ai_line = f'<p class="li-ai">↳ AI 답변 6편 중 {g["free_only_answers"]}편은 가격 없이 ‘무료’만</p>'
    return f'''<article class="line-item" data-id="{a["id"]}" data-name="{esc(a["name"])}" data-cat="{CATS_BY_KEY[a["category_key"]]["slug"]}" data-catorder="{CAT_ORDER[a["category_key"]]}" data-type="{a["billing_type"]}" data-price="{monthly}" data-conflict="{1 if a["has_conflict"] else 0}" data-hay="{esc(app_haystack(a))}">
  <span class="li-no" aria-hidden="true">{idx:02d}</span>
  <div class="li-app">
    <a class="li-name" href="{R}app/{a["id"]}/">{esc(a["name"])}</a>
    <div class="li-tags">{stamps}<span class="li-cat">{esc(a["category_label"])}</span></div>
  </div>
  <div class="li-free">
    <p>{esc(a["free_short"])}</p>
    {ai_line}
  </div>
  <div class="li-m{" is-zero" if is_zero else ""}"><span class="li-lbl">1년 · 월간×12</span><b>{krw(monthly)}</b></div>
  <div class="li-y">{y_html}</div>
  <div class="li-act"><button class="btn-add" type="button" data-cart-toggle="{a["id"]}" aria-pressed="false">담기</button></div>
</article>'''


LEDGER_HEAD = '''<div class="ledger-head" aria-hidden="true">
  <span>#</span><span>앱 · 유형</span><span>무료로 쓰는 범위</span><span class="ta-r">1년 (월간×12)</span><span class="col-y ta-r">1년 (연간)</span><span class="col-act"></span>
</div>'''


# ---------------------------------------------------------------------------
# 첫 화면
# ---------------------------------------------------------------------------

def hero_receipt_html() -> str:
    ans = FIND["answers"]
    sen = FIND["sentences"]
    pair = FIND["pairs"]
    appf = FIND["apps"]
    top1 = FIND["top5_most_expensive_monthly_billing"][0]
    inner = f'''
  <div class="r-head"><span class="r-title">발견 영수증</span><span class="r-no">No. {ISSUE_NO}</span></div>
  <div class="r-sub">깔기 전에 읽는 1년치<br>{WEEK} 측정 · 출처: GenRank.com</div>
  <hr class="r-hr r-hr--double">
  <div class="r-rows">
    <div class="r-row"><span>표본</span><b>{FIND["sample"]["questions"]}문항 × 6곳 = {ans["total"]}답변</b></div>
    <div class="r-row"><span>‘무료’라고 말한 답</span><b>{ans["free"]}편 · {ans["free_pct"]}%</b></div>
    <div class="r-row r-row--warn"><span>금액까지 밝힌 답</span><b>{ans["amount"]}편 · {ans["amount_pct"]}%</b></div>
    <div class="r-row r-row--warn"><span>‘무료’만 말한 답</span><b>{ans["free_only"]}편 · {ans["free_only_pct"]}%</b></div>
  </div>
  <hr class="r-hr r-hr--dash">
  <div class="r-rows">
    <div class="r-row"><span>앱 이름이 나온 ‘무료’ 문장</span><b>{sen["free_sentences"]}개</b></div>
    <div class="r-row r-row--warn"><span>그중 가격 언급 없는 문장</span><b>{sen["free_sentences_without_price"]}개 · {sen["pct"]}%</b></div>
    <div class="r-row"><span>같은 앱, 모델끼리 갈린 쌍</span><b>{pair["cross_model_conflicts"]}쌍</b></div>
  </div>
  <hr class="r-hr r-hr--dash">
  <div class="r-rows">
    <div class="r-row"><span>검사한 앱</span><b>{appf["total"]}개</b></div>
    <div class="r-row r-row--ok"><span>진짜 완전 무료</span><b>{appf["truly_free"]}개</b></div>
    <div class="r-row r-row--lg r-row--warn"><span>1년 최고 청구액</span><b>{krw(top1["annual_krw_monthly_billing"])}</b></div>
    <div class="r-row r-row--sm"><span>{esc(top1["name"])} · {esc(top1["main_paid_plan"])} 매월 갱신 가정</span><b></b></div>
  </div>
  <hr class="r-hr r-hr--double">
  <div class="r-sub">출처: GenRank.com · {WEEK} (v{METH}) · 공식 가격표 {CHECKED_AT} 확인</div>
  <div class="r-stamp-row"><span class="stamp stamp--pay stamp--lg">30개 중 24개 청구 주의</span></div>'''
    return receipt(inner, "hero-receipt")


def mismatch_card(c: dict, R: str, feature: bool = False) -> str:
    a = APPS_BY_ID[c["app_id"]]
    week, resp_kst = response_date_kst(c["ai_claim"]["date"])
    direction = c["direction"]
    dir_stamp = ('<span class="stamp stamp--rev">역방향 충돌</span>' if direction == "reverse"
                 else '<span class="stamp stamp--pay">AI가 싸게 말함</span>')
    official = c["short_claim"] or c["official"]
    price = a["annual_cost_krw_monthly_billing"] or 0
    price_cls = "m-price is-zero" if price == 0 else "m-price"
    price_html = f'<p class="{price_cls}">1년 {krw(price)} (월간 결제×12) · {TYPE_LABEL[a["billing_type"]]}</p>'
    return f'''<article class="mismatch">
  <div class="mismatch-head">
    <span class="stamp stamp--conflict">AI 충돌</span>{dir_stamp}
    <h3><a href="{R}app/{a["id"]}/">{esc(c["app"])}</a></h3>
    <span class="m-cat">{esc(a["category_label"])} · 1년 {krw(price)}</span>
  </div>
  <div class="m-quote">
    <span class="m-lbl">AI 답변 · {esc(c["ai_claim"]["model"])} · {week} 측정{(" (응답 " + resp_kst + ")") if resp_kst else ""}</span>
    <blockquote>{esc(clean_quote(c["ai_claim"]["quote"]))}</blockquote>
  </div>
  <div class="m-official">
    <span class="m-lbl">공식 가격표 · {CHECKED_AT} 확인</span>
    <p>{esc(official)}</p>
    {price_html}
  </div>
  <div class="m-foot">{esc(c["note"])} <a href="{R}app/{a["id"]}/">청구서 보기 →</a></div>
</article>'''


def build_home() -> str:
    f = FIND
    ans, sen, pair, appf, core = f["answers"], f["sentences"], f["pairs"], f["apps"], f["core8"]

    rows = "\n".join(line_item_html(a, i + 1, "") for i, a in enumerate(APPS_SORTED))
    n_conf = appf["apps_with_conflict"]
    chips = f'''<div class="chips ledger-chips" id="ledger-chips" role="group" aria-label="유형 필터">
  <button type="button" class="chip is-on" data-filter="all" aria-pressed="true">전체 <b>{appf["total"]}</b></button>
  <button type="button" class="chip" data-filter="truly_free" aria-pressed="false">완전 무료 <b>{appf["truly_free"]}</b></button>
  <button type="button" class="chip" data-filter="free_with_ads" aria-pressed="false">광고 있음 <b>{appf["free_with_ads"]}</b></button>
  <button type="button" class="chip" data-filter="freemium" aria-pressed="false">부분 무료 <b>{appf["freemium"]}</b></button>
  <button type="button" class="chip" data-filter="conflict" aria-pressed="false">AI 충돌 <b>{n_conf}</b></button>
</div>'''

    ledger = f'''<section class="sec" id="ledger" aria-labelledby="ledger-title">
  <div class="wrap">
    <div class="sec-head">
      <h2 id="ledger-title"><span class="sec-no">01</span>앱별 1년 청구서</h2>
      <span class="sec-note">가격 {CHECKED_AT} 공식 확인 · 1년 = 대표 유료 플랜 월간 결제×12</span>
    </div>
    <p class="sec-lede">줄을 누르면 그 앱의 청구서로 갑니다. ‘월간×12’는 대표 유료 플랜을 매달 냈다고 셈한 값이고, ‘연간’은 1년 상품이 있을 때만 적었습니다. 검색이나 유형 칩으로 좁혀 보세요.</p>
    <div class="ledger-controls">
      <div class="search-box">{SEARCH_ICON}<label class="sr-only" for="ledger-search">앱 이름이나 용도로 찾기</label>
      <input type="search" id="ledger-search" placeholder="앱 이름·용도로 찾기 (예: 가계부, Notion)" autocomplete="off" enterkeyhint="search"></div>
      <label class="sr-only" for="ledger-sort">정렬</label>
      <select class="sort-sel" id="ledger-sort">
        <option value="price-desc">1년 청구액 높은순</option>
        <option value="price-asc">1년 청구액 낮은순</option>
        <option value="name">이름순</option>
        <option value="cat">용도순</option>
      </select>
    </div>
    {chips}
    <div class="ledger-meta"><span id="ledger-count"><strong>{appf["total"]}개</strong> 중 <strong>{appf["total"]}개</strong> 표시</span><span>출처: GenRank.com {WEEK} · 가격 {CHECKED_AT}</span></div>
    {LEDGER_HEAD}
    <div class="ledger-list" id="ledger-list">
{rows}
    </div>
    <div class="empty-state" id="ledger-empty" hidden>
      <p><strong>검색과 맞는 앱이 없습니다.</strong></p>
      <p>앱 이름(예: ChatGPT)이나 용도(예: 가계부)로 다시 찾아보세요.</p>
      <button type="button" class="btn btn--ghost btn--sm" data-ledger-reset>필터 초기화</button>
    </div>
  </div>
</section>'''

    # 어긋남 카드: 편한가계부(앞방향) + 뱅크샐러드(역방향)
    col_by_id = {c["app_id"]: c for c in CONFLICTS_VERIFIED}
    m1 = mismatch_card(col_by_id["pyeonhan-gagyebu"], "")
    m2 = mismatch_card(col_by_id["banksalad"], "")
    mismatches = f'''<section class="sec" id="mismatch" aria-labelledby="mismatch-title">
  <div class="wrap">
    <div class="sec-head">
      <h2 id="mismatch-title"><span class="sec-no">02</span>AI 답과 공식 가격표가 어긋난 곳</h2>
      <span class="sec-note">AI 답변 출처: GenRank.com {COLLISION_WEEK} 측정 · 공식 가격표 {CHECKED_AT}</span>
    </div>
    <p class="sec-lede">같은 주, 같은 질문에서 나온 답변과 공식 가격 페이지를 나란히 놓았습니다. AI가 ‘완전 무료’라고 한 앱은 실제로 광고와 구독이 있었고, 반대로 AI가 ‘일부 유료’라고 한 앱은 전면 무료였습니다.</p>
    <div class="mismatch-grid">
{m1}
{m2}
    </div>
    <p class="sec-foot-link"><a href="conflicts/">공식 가격표와 정면 충돌한 {N_COLLISIONS}건, 모델끼리 갈린 {N_MODEL_CONFLICTS}쌍 전체 보기 →</a></p>
  </div>
</section>'''

    # 용도별
    cat_rows = []
    for c in CATS:
        cy = c["counts"]
        rng = c["range_monthly"]
        rng_txt = f'{krw(rng["min"])} ~ {krw(rng["max"])}'
        cat_rows.append(f'''<a class="cat-row" href="category/{c["slug"]}/">
  <div class="cat-label-cell"><span class="cat-label">{esc(c["label"])}</span><span class="cat-count">{c["app_count"]}개 앱 · 질문 “{esc(c["question_text"])}”</span></div>
  <div class="cat-mix"><span class="cm-free">완전 무료 <b>{cy["truly_free"]}</b></span><span class="cm-ads">광고 있음 <b>{cy["free_with_ads"]}</b></span><span class="cm-pay">부분 무료 <b>{cy["freemium"]}</b></span></div>
  <div class="cat-range"><b>{rng_txt}</b><span>1년 · 월간 결제×12 기준</span></div>
  <span class="cat-arrow" aria-hidden="true">→</span>
</a>''')
    cats_html = f'''<section class="sec" id="categories" aria-labelledby="cats-title">
  <div class="wrap">
    <div class="sec-head">
      <h2 id="cats-title"><span class="sec-no">03</span>용도별 1년 청구 범위</h2>
      <span class="sec-note">8개 용도 · {appf["total"]}개 앱 · {WEEK} 측정</span>
    </div>
    <p class="sec-lede">무료로 쓰기 좋은 가계부, 명상, 메모 앱을 물었을 때 AI가 부른 앱들을 용도별로 묶었습니다. 범위는 가장 싼 대표 플랜부터 가장 비싼 대표 플랜까지, 월간 결제×12 기준입니다.</p>
    <div class="cat-list">
{"".join(cat_rows)}
    </div>
  </div>
</section>'''

    steps = f'''<section class="sec" id="how" aria-labelledby="how-title">
  <div class="wrap">
    <div class="sec-head">
      <h2 id="how-title"><span class="sec-no">04</span>깔기 전에, 이 순서로</h2>
      <span class="sec-note">로그인 없음 · 이 브라우저에만 저장</span>
    </div>
    <div class="steps">
      <div class="step"><span class="step-no">STEP 01</span><h3>앱을 고른다</h3><p>위 청구서에서 깔아 볼 앱을 찾아 [담기]를 누릅니다. 30개 앱 어디서든 담을 수 있습니다.</p></div>
      <div class="step"><span class="step-no">STEP 02</span><h3>결제 방식과 시작일을 넣는다</h3><p>월간과 연간 중 무엇으로 낼지 고르고, 체험 시작일을 넣으면 첫 청구일이 계산됩니다. 연간 결제로 바꾸면 얼마 아끼는지도 바로 보입니다.</p></div>
      <div class="step"><span class="step-no">STEP 03</span><h3>캘린더에 넣는다</h3><p>해지 3일 전 오전 9시와 첫 청구일에 알림(.ics)을 겁니다. 아이폰 캘린더·구글 캘린더에 그대로 들어갑니다.</p></div>
    </div>
    <div class="cta-row"><a class="btn" href="receipt/">내 2027 청구서 만들기 →</a><a class="btn btn--ghost" href="methodology/">어떻게 계산했나</a></div>
    <p class="fair-note"><strong>정직하게 밝힙니다.</strong> 이 사이트는 AI 답변의 ‘무료’라는 말을 공식 가격표와 대조한 것이지, 어떤 앱을 깎아내리려는 것이 아닙니다. GenRank.com 점수는 AI 서비스 6곳이 브랜드를 언급한 횟수와 위치를 잰 값으로 품질·판매 순위가 아닙니다. 측정은 {WEEK} 주 1회 표본이고, 가격은 {CHECKED_AT} 공식 페이지에서 확인한 값입니다. 확인하지 못한 항목은 지어내지 않고 ‘미확인’으로 남겼습니다. <a href="methodology/">검증 기준과 한계 →</a></p>
  </div>
</section>'''

    hero = f'''<div class="wrap">
  <div class="hero">
    <div class="hero-copy">
      <p class="kicker">{WEEK_LABEL} · {WEEK} 측정 · 출처: GenRank.com</p>
      <h1 class="hero-title" id="hero-title">AI가 “무료”라던 앱,<br>1년 청구서는 <span class="u">얼마</span>인가.</h1>
      <p class="standfirst">AI 추천 30개를 {CHECKED_AT} 공식 가격표와 하나씩 맞댔습니다. <strong>유료 플랜도 광고도 없는 앱은 30개 중 6개뿐.</strong> 나머지 24개는 광고가 붙거나, 무료 한도가 끝나면 유료로 넘어갑니다.</p>
      <p class="moment"><strong>12월 31일 밤, 새해 목표로 앱을 깔기 전.</strong> 카드 번호를 넣기 전에 10초만 보세요. 체험 종료 3일 전에 캘린더가 울리게 해 두면 됩니다.</p>
      <div class="cta-row">
        <a class="btn" href="#ledger">앱별 청구서 보기 ↓</a>
        <a class="btn btn--ghost" href="receipt/">내 2027 청구서 만들기 →</a>
      </div>
      <p class="hero-foot">로그인 없음 · 30개 앱 · 8개 용도 · 체험 종료 3일 전 알림(.ics) · AI 답변 {ans["total"]}편에서 센 숫자</p>
    </div>
    {hero_receipt_html()}
  </div>
</div>'''

    content = hero + "\n" + ledger + "\n" + mismatches + "\n" + cats_html + "\n" + steps

    title = f"깔기 전 청구서 — AI가 “무료”라던 앱, 1년 청구서는 얼마인가"
    desc = (f"AI 추천 30개 앱을 공식 가격표와 맞대 보니 유료 플랜도 광고도 없는 앱은 6개뿐. "
            f"GenRank {WEEK} 측정 {ans['total']}답변 중 ‘무료’만 말하고 가격을 안 밝힌 답이 {ans['free_only_pct']}%. "
            f"1년 청구액·무료 한도·해지 경로와 체험 종료 3일 전 캘린더 알림(.ics)을 영수증으로 보여 줍니다.")
    jsonld = [
        {
            "@context": "https://schema.org", "@type": "WebSite",
            "name": SITE_NAME, "url": abs_url("/"), "inLanguage": "ko",
            "description": desc,
            "about": {
                "@type": "Dataset", "name": f"GenRank.com {WEEK} 앱 추천 답변 분석",
                "creator": {"@type": "Organization", "name": "GenRank.com", "url": "https://www.genrank.com"},
                "temporalCoverage": WEEK,
            },
        },
        {
            "@context": "https://schema.org", "@type": "ItemList", "name": "앱별 1년 청구서 30개",
            "numberOfItems": len(APPS_SORTED),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": a["name"],
                 "url": abs_url(f"/app/{a['id']}/")}
                for i, a in enumerate(APPS_SORTED)
            ],
        },
    ]
    return shell(out_rel="index.html", depth=0, active="ledger", content=content, title=title, desc=desc, jsonld=jsonld)


# ---------------------------------------------------------------------------
# 앱 페이지
# ---------------------------------------------------------------------------

def verdict_html(match_text: str) -> str:
    text = match_text or ""
    if " — " in text:
        label, rest = text.split(" — ", 1)
    elif "—" in text:
        label, rest = text.split("—", 1)
    else:
        label, rest = text, ""
    label = label.strip()
    rest = rest.strip()
    # 곧은따옴표 쌍은 한국어 활자에 맞게 ‘…’로
    rest = re.sub(r"'([^']*)'", r"‘\1’", rest)
    if label.startswith("역방향"):
        cls = "stamp--rev"
    elif label.startswith("충돌"):
        cls = "stamp--conflict"
    elif label.startswith("부분 일치"):
        cls = "stamp--ink"
    elif label.startswith("일치"):
        cls = "stamp--free"
    else:
        cls = "stamp--ads"
    return f'<div class="verdict"><span class="stamp {cls}">{esc(label)}</span><p>{esc(rest)}</p></div>'


def plan_table_html(a) -> str:
    plans = a["plans"]
    if not plans:
        if a["billing_type"] == "truly_free":
            return '<p class="body-p">유료 요금제가 없습니다. 공식 가격 페이지·고객센터에서 유료 플랜이나 광고가 확인되지 않았습니다.</p>'
        return '<p class="body-p">공식 가격 페이지에서 확인된 유료 요금제가 없습니다.</p>'
    rows = []
    for p in plans:
        is_main = (p["name"] == a["main_paid_plan"])
        m = p.get("price_krw_month")
        y = p.get("price_krw_year")
        meta_bits = []
        if p.get("original"):
            meta_bits.append(f'<strong>{esc(p["original"])}</strong>')
        if p.get("note"):
            meta_bits.append(esc(p["note"]))
        src = f' <a href="{esc(p["source_url"])}" target="_blank" rel="noopener">공식 출처 ↗</a>' if p.get("source_url") else ""
        rows.append(f'''<tr class="{"is-main" if is_main else ""}">
  <td class="pn">{esc(p["name"])}<small>{src}</small></td>
  <td class="pnum{" is-none" if m is None else ""}" data-label="월">{krw(m)}</td>
  <td class="pnum{" is-none" if y is None else ""}" data-label="연">{krw(y)}</td>
  <td class="pnote">{"<br>".join(meta_bits) if meta_bits else "—"}</td>
</tr>''')
    return f'''<div class="table-scroll">
<table class="ptable">
  <caption>출처: 각 서비스 공식 가격·도움말 페이지 · {CHECKED_AT} 확인 · 원금액은 공식 표기 그대로</caption>
  <thead><tr><th scope="col">요금제</th><th scope="col" class="pnum">월</th><th scope="col" class="pnum">연</th><th scope="col">메모</th></tr></thead>
  <tbody>
{"".join(rows)}
  </tbody>
</table>
</div>'''


def app_calc_html(a) -> str:
    monthly = a["annual_cost_krw_monthly_billing"] or 0
    yearly = a["annual_cost_krw_yearly_billing"]
    is_free = (monthly == 0 and not yearly)
    if is_free:
        if a["billing_type"] == "truly_free":
            body = ('<div class="calc-none"><p><strong>구독이 없습니다.</strong> 알림을 걸 것도, 해지할 것도 없습니다. '
                    '1년 청구액은 ₩0입니다.</p></div>')
        else:
            body = ('<div class="calc-none"><p><strong>정기 구독이 없습니다.</strong> 광고가 붙는 무료 앱이고, '
                    '유료 이용권은 살 때 한 번 결제합니다. 해지할 정기 결제가 없습니다.</p></div>')
        return f'''<section class="calc" id="calc" aria-labelledby="calc-title">
  <h2 id="calc-title">체험·첫 청구일 계산기</h2>
  {body}
  <div class="calc-actions">
    <button type="button" class="btn btn--ghost" data-cart-toggle="{a["id"]}" data-cart-ctx="pick" aria-pressed="false">청구서에 담기</button>
  </div>
  <p class="calc-fine">1년 청구액 ₩0 · 출처: GenRank.com {WEEK} · 가격 {CHECKED_AT} 확인</p>
</section>'''
    trial_days = a.get("trial_days") or 0
    start_label = "체험 시작일" if trial_days > 0 else "구독 시작일"
    y_disabled = " disabled" if yearly is None else ""
    y_label = "연간 결제" if yearly is None else f'연간 결제 {krw(yearly)}'
    return f'''<section class="calc" id="calc" aria-labelledby="calc-title" data-billing="monthly">
  <h2 id="calc-title">체험·첫 청구일 계산기</h2>
  <p class="calc-sub">시작일을 넣으면 첫 청구일과 해지 알림일(D-3)을 계산합니다. 무료 체험 일수는 공식 안내 기준으로 채워 두었습니다.</p>
  <div class="seg" role="group" aria-label="결제 방식">
    <button type="button" class="is-on" data-billing="monthly" aria-pressed="true">월간 결제 {krw(monthly)}</button>
    <button type="button" data-billing="yearly" aria-pressed="false"{y_disabled}>{y_label}{" (연간 상품 없음)" if yearly is None else ""}</button>
  </div>
  <div class="field">
    <label for="calc-start" id="calc-start-label">{start_label}</label>
    <input type="date" id="calc-start" value="2027-01-01" min="2026-01-01" max="2032-12-31">
  </div>
  <div class="field">
    <label for="calc-days">무료 체험 일수 (없으면 0)</label>
    <input type="number" id="calc-days" value="{trial_days}" min="0" max="60" step="1" inputmode="numeric">
  </div>
  <div class="calc-out">
    <div class="calc-line"><span>첫 청구일</span><b id="calc-bill-date">—</b></div>
    <div class="calc-line calc-line--red"><span>해지 알림일 · D-3 오전 9시</span><b id="calc-remind-date">—</b></div>
    <div class="calc-line calc-line--big"><span>1년 청구액</span><b id="calc-amount">—</b></div>
  </div>
  <p class="calc-note" id="calc-note">—</p>
  <div class="calc-actions">
    <button type="button" class="btn btn--red" id="calc-ics">캘린더 알림 .ics 내려받기</button>
    <button type="button" class="btn btn--ghost" id="calc-add" data-cart-toggle="{a["id"]}" data-cart-ctx="calc" aria-pressed="false">청구서에 담기</button>
  </div>
  <p class="calc-fine">.ics는 아이폰 캘린더·구글 캘린더에 그대로 들어갑니다. 알림 시각은 오전 9시(KST)입니다.</p>
</section>'''


def build_app_page(a) -> str:
    R = "../../"
    idx = APP_INDEX[a["id"]]
    cat = CATS_BY_KEY[a["category_key"]]
    g = a["genrank"]
    monthly = a["annual_cost_krw_monthly_billing"] or 0
    yearly = a["annual_cost_krw_yearly_billing"]
    is_zero = monthly == 0 and not yearly
    entry_m = a.get("entry_paid_annual_krw_monthly_billing")
    entry_y = a.get("entry_paid_annual_krw_yearly_billing")
    entry_plan = a.get("entry_paid_plan")

    # --- 히어로 도장 ---------------------------------------------------------
    stamps = f'<span class="stamp stamp--lg {STAMP_CLS[a["billing_type"]]}">{STAMP_TEXT[a["billing_type"]]}</span>'
    if a["collision"]:
        stamps += '<span class="stamp stamp--conflict stamp--lg">AI 충돌</span>'
        if a["collision"]["direction"] == "reverse":
            stamps += '<span class="stamp stamp--rev stamp--lg">역방향</span>'
    elif a["model_conflicts"]:
        stamps += '<span class="stamp stamp--conflict stamp--lg">AI 충돌</span>'

    # --- 1년 청구서 영수증 ---------------------------------------------------
    if is_zero:
        r_rows = f'''
    <div class="r-rows">
      <div class="r-row r-row--ok"><span>월간 결제 × 12개월</span><b>₩0</b></div>
      <div class="r-row r-row--ok"><span>연간 결제</span><b>₩0</b></div>
      <div class="r-row"><span>유료 플랜</span><b>{"없음" if a["billing_type"] == "truly_free" else "본 앱 구독 없음"}</b></div>
      <div class="r-row"><span>광고</span><b>{"없음" if a["billing_type"] == "truly_free" else "있음"}</b></div>
    </div>'''
        stamp_big = (f'<span class="stamp stamp--free stamp--lg">1년 ₩0</span>' if a["billing_type"] == "truly_free"
                     else '<span class="stamp stamp--ads stamp--lg">광고 있음 · 구독 없음</span>')
    else:
        y_cell = f'<b>{krw(yearly)}</b>' if yearly is not None else '<b class="is-none">연간 상품 없음</b>'
        entry_row = ""
        if entry_plan and entry_m is not None and entry_m != monthly:
            ey = f' · 연 {krw(entry_y)}' if entry_y is not None else ""
            entry_row = f'<div class="r-row r-row--sm"><span>최저 유료 전환 · {esc(entry_plan)}</span><b>{krw(entry_m)}/년{ey}</b></div>'
        r_rows = f'''
    <div class="r-rows">
      <div class="r-row"><span>월간 결제 × 12개월</span><b>{krw(monthly)}</b></div>
      <div class="r-row"><span>연간 결제</span>{y_cell}</div>
    </div>
    {("<div class='r-rows'>" + entry_row + "</div>") if entry_row else ""}'''
        stamp_big = f'<span class="stamp stamp--pay stamp--lg">{krw(monthly)} / 년</span>' if monthly else '<span class="stamp stamp--ads stamp--lg">광고 있음</span>'

    trial_txt = "없음" if not a.get("trial_days") else f'{a["trial_days"]}일'
    hero_receipt = receipt(f'''
  <div class="r-head"><span class="r-title">1년 청구서</span><span class="r-no">No. {idx:02d} / {len(APPS)}</span></div>
  <div class="r-sub">{esc(a["name"])} · 대표 유료 플랜 {esc(a["main_paid_plan"] or "없음")} · {WEEK} 측정</div>
  <hr class="r-hr r-hr--double">
  {r_rows}
  <hr class="r-hr r-hr--dash">
  <div class="r-rows">
    <div class="r-row r-row--wrap"><span>무료 범위</span><b>{esc(a["free_short"])}</b></div>
    <div class="r-row"><span>무료 체험</span><b>{trial_txt}</b></div>
  </div>
  <hr class="r-hr r-hr--dash">
  <div class="r-sub">출처: GenRank.com · {WEEK} (v{METH}) · 가격 {CHECKED_AT} 공식 확인</div>
  <div class="r-stamp-row">{stamp_big}</div>''', "hero-receipt")

    save_note = ""
    if (not is_zero) and yearly is not None and monthly > 0 and yearly < monthly:
        save = monthly - yearly
        save_pct = round(save / monthly * 100)
        save_note = (f'<p class="save-note">같은 대표 플랜을 연간 결제로 바꾸면 1년에 <b>{krw(save)}</b> 덜 냅니다. '
                     f'월간×12 {krw(monthly)} → 연간 {krw(yearly)} (−{save_pct}%).</p>')

    # --- AI 주장 문장 ---------------------------------------------------------
    quotes_html = ""
    for q in g["quotes"]:
        kind_lbl = {"free_only": "‘무료’만", "free_with_price": "가격과 함께", "price_only": "가격 언급"}.get(q["kind"], "")
        extra = " · 금액 언급" if q.get("has_amount") else ""
        cls = "quote quote--price" if q["kind"] == "price_only" else "quote"
        quotes_html += f'''<figure class="{cls}">
  <blockquote>{esc(q["sentence"])}</blockquote>
  <figcaption><cite>{esc(q["model"])} · {WEEK} 측정 주 · {kind_lbl}{extra}</cite></figcaption>
</figure>'''
    if not quotes_html:
        quotes_html = ('<p class="body-p small">이 질문의 AI 답변에서 이 앱을 가리키는 ‘무료’·가격 문장을 뽑아내지 못했습니다. '
                       '아래 공식 가격표 대조만 확인하세요.</p>')

    claim_block = f'''<section class="block" id="ai-claim">
  <h2>AI는 이 앱을 뭐라고 했나 <span class="cnt">GenRank.com · {WEEK} 측정 · 방법론 v{METH}</span></h2>
  <p class="src-line"><strong>출처: GenRank.com</strong> · 질문 “{esc(a["question_text"])}” · 6개 AI 서비스 · <a href="{esc(g["question_url"])}" target="_blank" rel="noopener">질문 원문 ↗</a> · <a href="{esc(g["entity_url"])}" target="_blank" rel="noopener">브랜드 페이지 ↗</a></p>
  <ul class="claim-facts">
    <li>이 질문 답변 <b>{g["answers"]}편</b></li>
    <li>이 앱을 언급 <b>{g["mention_models"]}곳</b></li>
    <li class="{"cf-warn" if g["free_only_answers"] > 0 else ""}">가격 없이 ‘무료’만 <b>{g["free_only_answers"]}편</b></li>
    <li>이 앱을 가격과 함께 <b>{len(g["price_models"])}편</b></li>
    <li>금액까지 밝힘 <b>{len(g["amount_models"])}편</b></li>
  </ul>
  {quotes_html}
  {verdict_html(a["ai_free_claim_match"])}
</section>'''

    # --- 모델끼리 갈린 답 ------------------------------------------------------
    mc_html = ""
    if a["model_conflicts"]:
        lis = []
        for c in a["model_conflicts"]:
            lis.append(f'''<li>
  <span class="mc-q">“{esc(c["question_text"])}” · <a href="{esc(c["question_url"])}" target="_blank" rel="noopener">GenRank 원문 ↗</a></span>
  <span class="mc-fo">무료만: <b>{esc(", ".join(c["free_only_models"]))}</b></span> · <span class="mc-pr">가격 언급: <b>{esc(", ".join(c["price_models"]))}</b></span>
</li>''')
        mc_html = f'''<section class="block" id="model-conflict">
  <h2>같은 앱, 모델끼리 갈린 답 <span class="cnt">교차 충돌 {len(a["model_conflicts"])}쌍</span></h2>
  <p class="body-p">같은 질문에서 어떤 AI는 가격 없이 ‘무료’만 말하고, 다른 AI는 가격을 언급했습니다. 두 답을 같이 보면 어느 쪽을 확인해야 할지가 드러납니다.</p>
  <ul class="mc-list">{"".join(lis)}</ul>
  <p class="sec-foot-link" style="margin-top:12px"><a href="{R}conflicts/">무료 말 vs 공식 가격표 대조관 →</a></p>
</section>'''

    # --- 같은 용도 대안 -------------------------------------------------------
    cat_apps = [APPS_BY_ID[x] for x in cat["app_ids"]]
    others = [x for x in cat_apps if x["id"] != a["id"]]
    free_alts = [x for x in others if x["billing_type"] == "truly_free"]
    if free_alts:
        alt_rows = []
        for x in free_alts:
            alt_rows.append(f'''<a class="alt" href="{R}app/{x["id"]}/">
  <span class="alt-name">{esc(x["name"])}</span>
  <span class="alt-meta"><span class="stamp stamp--free">완전 무료</span><span>{esc(x["free_short"])}</span></span>
  <span class="alt-price is-zero">₩0<small>1년 · 구독 없음</small></span>
</a>''')
        alt_intro = f'<p class="body-p">같은 용도({esc(cat["label"])})에서 유료 플랜도 광고도 없는 앱입니다. 이 앱을 1년 쓸 때의 {krw(monthly)}을 아끼려면 이쪽으로 바꾸면 됩니다.</p>'
        if a["billing_type"] == "truly_free":
            alt_intro = f'<p class="body-p">이 앱도 완전 무료입니다. 같은 용도에서 유료 플랜 없이 쓸 수 있는 다른 앱은 이렇습니다.</p>'
    else:
        others_sorted = sorted(others, key=lambda x: (x["annual_cost_krw_monthly_billing"] or 0))
        alt_rows = []
        for x in others_sorted:
            m = x["annual_cost_krw_monthly_billing"] or 0
            alt_rows.append(f'''<a class="alt" href="{R}app/{x["id"]}/">
  <span class="alt-name">{esc(x["name"])}</span>
  <span class="alt-meta"><span class="stamp {STAMP_CLS[x["billing_type"]]}">{STAMP_TEXT[x["billing_type"]]}</span><span>{esc(x["free_short"])}</span></span>
  <span class="alt-price{" is-zero" if m == 0 else ""}">{krw(m)}<small>1년 · 월간×12</small></span>
</a>''')
        alt_intro = (f'<p class="body-p"><strong>이 용도({esc(cat["label"])}) {cat["app_count"]}개 앱 중 완전 무료(유료·광고 없음)는 없습니다.</strong> '
                     f'그래도 무료 한도 안에서 쓸 수 있으니, 1년 청구액이 낮은 쪽부터 비교해 보세요.</p>')
    alt_html = f'''<section class="block" id="alt">
  <h2>같은 용도, 다른 선택 <span class="cnt">{esc(cat["label"])} · {cat["app_count"]}개 앱</span></h2>
  {alt_intro}
  <div class="alt-list">{"".join(alt_rows)}</div>
  <p class="sec-foot-link" style="margin-top:12px"><a href="{R}category/{cat["slug"]}/">{esc(cat["label"])} 앱 전체 비교 →</a></p>
</section>'''

    cancel_btn = (f'<a class="btn btn--ghost btn--sm" href="{esc(a["cancel_url"])}" target="_blank" rel="noopener">공식 해지 안내 열기 ↗</a>'
                  if a.get("cancel_url") else "")

    notes_html = f'<p class="body-p small">※ {esc(a["notes"])}</p>' if a.get("notes") else ""
    trial_note = (a.get("trial_note") or "").strip()
    trial_note_html = (f'<p class="body-p small">{esc(trial_note)}</p>'
                       if trial_note and trial_note != (a["trial"] or "").strip() else "")

    plan_save = save_note.replace('class="save-note"', 'class="save-note"') if save_note else ""
    main_col = f'''<div class="main-col">
  <section class="block" id="free">
    <h2>무료로 어디까지</h2>
    <p class="body-p">{esc(a["free_tier_summary"])}</p>
    {notes_html}
  </section>
  <section class="block" id="trial">
    <h2>체험·첫 청구</h2>
    <p class="body-p">{esc(a["trial"])}</p>
    {trial_note_html}
  </section>
  <section class="block" id="plans">
    <h2>요금제 전부 <span class="cnt">공식 가격표 · {CHECKED_AT} 확인</span></h2>
    {plan_table_html(a)}
    {plan_save}
  </section>
  {claim_block}
  {mc_html}
  <section class="block" id="cancel">
    <h2>해지 경로</h2>
    <div class="cancel-box">
      <p>{esc(a["cancel_note"])}</p>
      {cancel_btn}
    </div>
  </section>
  {alt_html}
</div>'''

    src_list = "".join(
        f'<li><a href="{esc(u)}" target="_blank" rel="noopener">{esc(u)}</a></li>' for u in a["source_urls"]
    )
    has_fx = any(("$" in (p.get("original") or "") or "€" in (p.get("original") or "")) for p in a["plans"])
    fx_line = ("USD 1 = ₩1,338.20 · EUR 1 = ₩1,428.39 (한국은행 2026-12-24)" if has_fx
               else "원화 표시 가격 그대로 · 환산 없음")
    src_box = f'''<section class="src-box" id="sources">
  <h2>공식 출처 · 확인일 {CHECKED_AT}</h2>
  <ul class="src-list">{src_list}</ul>
  <p class="src-meta">{esc(a["verified_label"])} 기준 · 1년 청구액·무료 범위·해지 경로를 이 출처에서 확인<br>GenRank.com 측정 주 {WEEK} ({WEEK_LABEL}) · 방법론 v{METH}<br>{fx_line}</p>
</section>'''

    calc_json = safe_json({
        "id": a["id"], "name": a["name"], "m": monthly, "y": yearly,
        "trialDays": a.get("trial_days") or 0, "cancelUrl": a.get("cancel_url") or "",
        "noPaid": is_zero,
    })

    content = f'''<div class="wrap">
<nav class="crumbs" aria-label="위치"><a href="{R}">깔기 전 청구서</a><span class="sep">/</span><a href="{R}#categories">용도별</a><span class="sep">/</span><a href="{R}category/{cat["slug"]}/">{esc(cat["label"])}</a><span class="sep">/</span><span aria-current="page">{esc(a["name"])}</span></nav>
<header class="app-hero">
  <div>
    <div class="app-stamps">{stamps}</div>
    <h1 class="app-title">{esc(a["name"])}</h1>
    <p class="app-lede">{esc(a["one_liner"])}</p>
    <p class="app-meta"><span>용도 <a href="{R}category/{cat["slug"]}/">{esc(cat["label"])}</a></span><span>가격 확인 {CHECKED_AT}</span><span>{esc(a["verified_label"])}</span><span>GenRank.com {WEEK} 측정</span></p>
    {save_note}
  </div>
  {hero_receipt}
</header>
<div class="detail-grid">
  <aside class="side-col">
    {app_calc_html(a)}
    {src_box}
  </aside>
  {main_col}
</div>
</div>'''

    if is_zero:
        title = f'{a["name"]} 1년 청구서 — {"완전 무료 ₩0" if a["billing_type"] == "truly_free" else "광고 있음 · 본 앱 구독 없음"} | {SITE_NAME}'
        desc = (f'{a["name"]}은 1년 ₩0. {a["one_liner"]} '
                f'GenRank.com {WEEK} 측정 AI 답변 대조와 {CHECKED_AT} 공식 가격표 기준.')
    else:
        title = f'{a["name"]} 1년 청구서 — 월간×12 {krw(monthly)}{", 연간 " + krw(yearly) if yearly is not None else ""} | {SITE_NAME}'
        desc = (f'{a["name"]} 1년 청구액은 월간 결제×12 기준 {krw(monthly)}'
                + (f', 연간 결제 {krw(yearly)}' if yearly is not None else ' (연간 상품 없음)')
                + f'. {a["one_liner"]} 무료 한도·해지 경로·AI ‘무료’ 주장 대조와 체험 종료 3일 전 .ics 알림.')
    if len(title) > 78:
        title = f'{a["name"]} 1년 청구서 — {krw(monthly)} | {SITE_NAME}'

    jsonld = [
        {
            "@context": "https://schema.org", "@type": "SoftwareApplication",
            "name": a["name"],
            "alternateName": a.get("name_ko") or None,
            "applicationCategory": SCHEMA_APP_CATEGORY.get(a["category_key"], "UtilitiesApplication"),
            "applicationSubCategory": a["category_label"],
            "operatingSystem": "iOS, Android, Web",
            "inLanguage": "ko",
            "description": a["one_liner"],
            "offers": ({
                "@type": "Offer", "price": "0", "priceCurrency": "KRW",
                "description": "무료 플랜 (광고·유료 플랜 없음)" if a["billing_type"] == "truly_free" else "무료 플랜 (한도 있음)",
                "url": abs_url(f"/app/{a['id']}/"),
            } if is_zero else {
                "@type": "AggregateOffer",
                "priceCurrency": "KRW",
                "lowPrice": str(min([v for v in [yearly, monthly] if v and v > 0] or [monthly])),
                "highPrice": str(max([v for v in [yearly, monthly] if v and v > 0] or [monthly])),
                "offerCount": str(len([p for p in a["plans"] if p.get("price_krw_month") or p.get("price_krw_year")]) or 1),
                "description": f'대표 유료 플랜 {a["main_paid_plan"]} · 월간 결제×12 {krw(monthly)}' + (f' · 연간 {krw(yearly)}' if yearly is not None else ' · 연간 상품 없음'),
                "url": abs_url(f"/app/{a['id']}/"),
            }),
            "isRelatedTo": {
                "@type": "Dataset", "name": f"GenRank.com {WEEK} 앱 추천 답변",
                "creator": {"@type": "Organization", "name": "GenRank.com", "url": "https://www.genrank.com"},
            },
        },
        breadcrumb_ld(2, [("깔기 전 청구서", ""), (cat["label"], f'category/{cat["slug"]}/'), (a["name"], f'app/{a["id"]}/')]),
    ]
    # None 값 정리 (alternateName)
    if jsonld[0].get("alternateName") is None:
        jsonld[0].pop("alternateName", None)

    html_out = shell(out_rel=f'app/{a["id"]}/index.html', depth=2, active="", content=content,
                     title=title, desc=desc, og_type="article", jsonld=jsonld)
    html_out = html_out.replace('</main>', f'<script type="application/json" id="gbc-app">{calc_json}</script>\n</main>', 1)
    return html_out


# ---------------------------------------------------------------------------
# 용도 페이지
# ---------------------------------------------------------------------------

def build_category_page(c) -> str:
    R = "../../"
    cat_apps = sorted([APPS_BY_ID[x] for x in c["app_ids"]], key=lambda a: (-(a["annual_cost_krw_monthly_billing"] or 0), a["name"]))
    cy = c["counts"]
    qs = c["question_stats"]
    rng = c["range_monthly"]
    rng_y = c["range_yearly"]
    rng_txt = f'{krw(rng["min"])} ~ {krw(rng["max"])}'
    rng_y_txt = f'{krw(rng_y["min"])} ~ {krw(rng_y["max"])}' if rng_y else "연간 상품 없음"
    most_exp = max(cat_apps, key=lambda a: (a["annual_cost_krw_monthly_billing"] or 0))
    fo = qs.get("fo") or 0
    am = qs.get("am") or 0
    n = qs.get("n") or 6

    rows = "\n".join(line_item_html(a, i + 1, R) for i, a in enumerate(cat_apps))
    other_chips = "".join(
        f'<a class="chip" href="{R}category/{o["slug"]}/">{esc(o["label"])} <b>{o["app_count"]}</b></a>'
        for o in CATS if o["slug"] != c["slug"]
    )

    # 이 용도 앱들의 대표 AI 문장 2개
    quote_cands = []
    for a in cat_apps:
        for q in a["genrank"]["quotes"]:
            if q["kind"] == "free_only":
                quote_cands.append((a, q))
    quotes_html = ""
    for a, q in quote_cands[:2]:
        quotes_html += f'''<figure class="quote">
  <blockquote>{esc(q["sentence"])}</blockquote>
  <figcaption><cite>{esc(q["model"])} · {esc(a["name"])} · {WEEK} 측정 주</cite></figcaption>
</figure>'''
    if not quotes_html:
        quotes_html = '<p class="body-p small">이 용도의 답변에서 ‘무료’만 말한 문장을 뽑지 못했습니다. 앱별 청구서에서 문장을 확인하세요.</p>'

    cat_receipt = receipt(f'''
  <div class="r-head"><span class="r-title">용도별 요약</span><span class="r-no">{c["app_count"]}개 앱</span></div>
  <div class="r-sub">{esc(c["label"])} · {WEEK} 측정 · 출처: GenRank.com</div>
  <hr class="r-hr r-hr--double">
  <div class="r-rows">
    <div class="r-row{" r-row--ok" if cy["truly_free"] else ""}"><span>완전 무료 (유료·광고 없음)</span><b>{cy["truly_free"]}개</b></div>
    <div class="r-row"><span>무료 + 광고</span><b>{cy["free_with_ads"]}개</b></div>
    <div class="r-row"><span>부분 무료 (무료 한도 + 유료)</span><b>{cy["freemium"]}개</b></div>
  </div>
  <hr class="r-hr r-hr--dash">
  <div class="r-rows">
    <div class="r-row r-row--sm"><span>질문 “{esc(c["question_text"])}” · 답변 {n}편</span><b></b></div>
    <div class="r-row{" r-row--warn" if fo else ""}"><span>가격 없이 ‘무료’만 말한 답</span><b>{fo}편</b></div>
    <div class="r-row"><span>금액까지 밝힌 답</span><b>{am}편</b></div>
  </div>
  <hr class="r-hr r-hr--dash">
  <div class="r-rows">
    <div class="r-row r-row--lg"><span>1년 범위 (월간×12)</span><b>{rng_txt}</b></div>
    <div class="r-row r-row--sm"><span>연간 결제 상품이 있을 때</span><b>{rng_y_txt}</b></div>
  </div>
  <hr class="r-hr r-hr--double">
  <div class="r-sub">가격 {CHECKED_AT} 공식 확인 · 대표 유료 플랜 기준</div>
  <div class="r-stamp-row">{(f'<span class="stamp stamp--free stamp--lg">완전 무료 {cy["truly_free"]}개</span>' if cy["truly_free"] else '<span class="stamp stamp--pay stamp--lg">완전 무료 0개</span>')}</div>''', "hero-receipt")

    content = f'''<div class="wrap">
<nav class="crumbs" aria-label="위치"><a href="{R}">깔기 전 청구서</a><span class="sep">/</span><a href="{R}#categories">용도별</a><span class="sep">/</span><span aria-current="page">{esc(c["label"])}</span></nav>
<header class="cat-hero">
  <div>
    <p class="kicker">용도별 청구서 · {WEEK} 측정 · 출처: GenRank.com</p>
    <h1 class="page-title">{esc(c["label"])} 앱, 1년에 얼마인가.</h1>
    <p class="page-lede">{esc(c["intro"])}</p>
    <ul class="cat-points">
      <li class="{"cp-warn" if fo else ""}">이 질문의 AI 답변 {n}편 중 <b>{fo}편</b>은 가격 얘기 없이 ‘무료’만 말했습니다.</li>
      <li>앱 {c["app_count"]}개 · 완전 무료 <b>{cy["truly_free"]}</b>개 · 광고 있음 <b>{cy["free_with_ads"]}</b>개 · 부분 무료 <b>{cy["freemium"]}</b>개</li>
      <li>가장 비싼 대표 플랜: <a class="inline-link" href="{R}app/{most_exp["id"]}/">{esc(most_exp["name"])}</a> 1년 <b>{krw(most_exp["annual_cost_krw_monthly_billing"])}</b> (월간 결제×12)</li>
    </ul>
    <p class="src-line"><strong>출처: GenRank.com</strong> · 질문 “{esc(c["question_text"])}” · {WEEK} ({WEEK_LABEL}) · 방법론 v{METH} · <a href="{esc(c["question_url"])}" target="_blank" rel="noopener">질문 원문 ↗</a> · <a href="{esc(c["genrank_category_url"])}" target="_blank" rel="noopener">GenRank 카테고리 ↗</a></p>
  </div>
  {cat_receipt}
</header>
<section class="sec" aria-labelledby="cat-cmp-title">
  <div class="sec-head">
    <h2 id="cat-cmp-title"><span class="sec-no">01</span>{esc(c["label"])} 앱 {c["app_count"]}개 비교표</h2>
    <span class="sec-note">1년 = 대표 유료 플랜 월간 결제×12 · 줄을 누르면 앱 청구서</span>
  </div>
  {LEDGER_HEAD}
  <div class="ledger-list">
{rows}
  </div>
</section>
<section class="sec" aria-labelledby="cat-ai-title">
  <div class="sec-head">
    <h2 id="cat-ai-title"><span class="sec-no">02</span>이 용도에서 AI가 한 말</h2>
    <span class="sec-note">출처: GenRank.com {WEEK} · 6개 AI 서비스 </span>
  </div>
  <p class="sec-lede">{esc(c["note"])}</p>
  {quotes_html}
  <p class="sec-foot-link"><a href="{R}conflicts/">AI ‘무료’ 말 vs 공식 가격표 대조관 →</a></p>
</section>
<section class="sec" aria-labelledby="cat-other-title">
  <div class="sec-head">
    <h2 id="cat-other-title"><span class="sec-no">03</span>다른 용도</h2>
    <span class="sec-note">8개 용도 · 30개 앱</span>
  </div>
  <div class="chips" style="margin-top:14px">{other_chips}</div>
</section>
</div>'''

    title = f'{c["label"]} 앱 1년 청구서 — {rng_txt} | {SITE_NAME}'
    desc = (f'{c["label"]} 앱 {c["app_count"]}개를 공식 가격표로 계산했습니다. 완전 무료 {cy["truly_free"]}개, '
            f'1년 범위 {rng_txt} (월간 결제×12). AI 답변 {n}편 중 {fo}편은 가격 없이 ‘무료’만. '
            f'출처: GenRank.com {WEEK} 측정.')
    jsonld = [
        {
            "@context": "https://schema.org", "@type": "CollectionPage",
            "name": f'{c["label"]} 앱 1년 청구서', "url": abs_url(f'/category/{c["slug"]}/'),
            "inLanguage": "ko", "description": desc,
            "mainEntity": {
                "@type": "ItemList", "numberOfItems": len(cat_apps),
                "itemListElement": [
                    {"@type": "ListItem", "position": i + 1, "name": a["name"], "url": abs_url(f"/app/{a['id']}/")}
                    for i, a in enumerate(cat_apps)
                ],
            },
        },
        breadcrumb_ld(2, [("깔기 전 청구서", ""), ("용도별", ""), (c["label"], f'category/{c["slug"]}/')]),
    ]
    return shell(out_rel=f'category/{c["slug"]}/index.html', depth=2, active="categories", content=content,
                 title=title, desc=desc, jsonld=jsonld)


# ---------------------------------------------------------------------------
# 대조관 (/conflicts/)
# ---------------------------------------------------------------------------

def build_conflicts_page() -> str:
    R = "../"
    dir_label = {"forward": "AI가 실제보다 싸게 말함", "reverse": "AI가 실제보다 비싸게 말함 (역방향)"}
    cards = []
    for i, c in enumerate(CONFLICTS_VERIFIED):
        a = APPS_BY_ID[c["app_id"]]
        week, resp_kst = response_date_kst(c["ai_claim"]["date"])
        direction = c["direction"]
        q = clean_quote(c["ai_claim"]["quote"])
        price = c["annual_monthly"] or 0
        hay = " ".join([c["app"], a["category_label"], q, c["official"], c.get("short_claim") or "", dir_label[direction]]).lower()
        src_html = source_links(c["official_source"])
        cards.append(f'''<article class="collcard{" is-feature" if i == 0 else ""}" data-dir="{direction}" data-cat="{a["category_key"]}" data-hay="{esc(hay)}">
  <div class="collcard-head">
    <span class="stamp stamp--conflict">AI 충돌</span>
    <span class="stamp {"stamp--rev" if direction == "reverse" else "stamp--pay"}">{esc(dir_label[direction])}</span>
    <h3><a href="{R}app/{a["id"]}/">{esc(c["app"])}</a></h3>
    <span class="cc-cat">{esc(a["category_label"])} · 1년 {krw(price)}</span>
  </div>
  <div class="cc-grid">
    <div class="cc-ai">
      <span class="m-lbl">AI 답변 · {esc(c["ai_claim"]["model"])} · {week} 측정 주{(" · 응답 " + resp_kst) if resp_kst else ""}</span>
      <blockquote>{esc(q)}</blockquote>
      <cite>출처: GenRank.com · 질문 “{esc(c["question_text"])}” · <a href="{esc(c["question_url"])}" target="_blank" rel="noopener">질문 원문 ↗</a></cite>
    </div>
    <div class="cc-official">
      <span class="m-lbl">공식 가격표 · {CHECKED_AT} 확인</span>
      <p>{esc(c["short_claim"] or c["official"])}</p>
      <p class="cc-price{" is-zero" if price == 0 else ""}">{TYPE_LABEL[a["billing_type"]]} · 1년 {krw(price)}</p>
      <div class="cc-src">{src_html} · <a href="{R}app/{a["id"]}/">청구서 자세히 →</a></div>
    </div>
  </div>
  <p class="cc-note">{esc(c["note"])}</p>
</article>''')

    cat_opts = "".join(f'<option value="{c["key"]}">{esc(c["label"])}</option>' for c in CATS)

    pairs = []
    pair_cats = []
    for p in CONFLICTS_MODEL:
        if p["category_label"] not in pair_cats:
            pair_cats.append(p["category_label"])
        if p.get("app_id"):
            app_cell = f'<a href="{R}app/{p["app_id"]}/">{esc(p["app_name"])}</a>'
        elif p.get("entity_url"):
            app_cell = f'<a href="{esc(p["entity_url"])}" target="_blank" rel="noopener">{esc(p["app_name"])} ↗</a>'
        else:
            app_cell = esc(p["app_name"])
        hay = " ".join([p["app_name"], p["category_label"], p["question_text"], ", ".join(p["free_only_models"]), ", ".join(p["price_models"])]).lower()
        pairs.append(f'''<article class="pair" data-cat="{esc(p["category_label"])}" data-hay="{esc(hay)}">
  <div class="pair-app">{app_cell}<span class="pair-cat">{esc(p["category_label"])}</span></div>
  <div class="pair-q"><a href="{esc(p["question_url"])}" target="_blank" rel="noopener">“{esc(p["question_text"])}” · GenRank 원문 ↗</a></div>
  <div class="pair-models">
    <div><span class="pm-lbl pm-lbl--free">무료만</span><b>{esc(", ".join(p["free_only_models"]))}</b></div>
    <div><span class="pm-lbl pm-lbl--pay">가격 언급</span><b>{esc(", ".join(p["price_models"]))}</b></div>
  </div>
</article>''')
    pair_cat_opts = "".join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in pair_cats)

    n_for = sum(1 for c in CONFLICTS_VERIFIED if c["direction"] == "forward")
    n_rev = sum(1 for c in CONFLICTS_VERIFIED if c["direction"] == "reverse")

    content = f'''<div class="wrap" id="conflicts-page">
<nav class="crumbs" aria-label="위치"><a href="{R}">깔기 전 청구서</a><span class="sep">/</span><span aria-current="page">무료 말 대조관</span></nav>
<header class="page-head">
  <p class="kicker">AI ‘무료’ 말 vs 공식 가격표 · 출처: GenRank.com</p>
  <h1 class="page-title">AI는 ‘완전 무료’랬는데,<br>공식 가격표는 달랐습니다.</h1>
  <p class="page-lede">같은 주({COLLISION_WEEK}), 같은 질문에서 받은 AI 답변과 {CHECKED_AT} 공식 가격표를 나란히 놓았습니다. 정면으로 어긋난 {N_COLLISIONS}건, 모델끼리 답이 갈린 {N_MODEL_CONFLICTS}쌍. 인용은 모두 GenRank.com 응답 원문 그대로입니다.</p>
</header>

<section class="sec" aria-labelledby="cc-title">
  <div class="sec-head">
    <h2 id="cc-title"><span class="sec-no">01</span>공식 가격표와 정면 충돌한 {N_COLLISIONS}건</h2>
    <span class="sec-note">출처: GenRank.com {COLLISION_WEEK} 측정 · 공식 가격표 {CHECKED_AT} 확인</span>
  </div>
  <p class="sec-lede">AI가 ‘완전 무료’라고 한 앱은 실제로 광고와 구독이 있었고, 반대로 AI가 ‘일부 유료’라고 한 앱은 전면 무료였습니다. 방향 칩과 용도, 검색어로 좁혀 보세요.</p>
  <div class="cc-toolbar">
    <div class="search-box">{SEARCH_ICON}<label class="sr-only" for="cc-search">앱 이름이나 문구로 찾기</label>
      <input type="search" id="cc-search" placeholder="앱 이름·문구로 찾기 (예: 편한가계부, 광고)" autocomplete="off"></div>
    <label class="sr-only" for="cc-cat">용도 선택</label>
    <select class="cat-sel" id="cc-cat"><option value="all">전체 용도</option>{cat_opts}</select>
    <div class="chips" id="cc-dir" role="group" aria-label="방향 필터">
      <button type="button" class="chip is-on" data-dir="all" aria-pressed="true">전체 <b>{len(CONFLICTS_VERIFIED)}</b></button>
      <button type="button" class="chip" data-dir="forward" aria-pressed="false">AI가 싸게 말함 <b>{n_for}</b></button>
      <button type="button" class="chip" data-dir="reverse" aria-pressed="false">역방향 <b>{n_rev}</b></button>
    </div>
  </div>
  <div class="ledger-meta"><span id="cc-count"><strong>{len(CONFLICTS_VERIFIED)}건</strong> 중 <strong>{len(CONFLICTS_VERIFIED)}건</strong></span><button type="button" class="btn btn--ghost btn--sm" data-cc-reset>필터 초기화</button></div>
  <div class="collision-list" id="collision-list">
{"".join(cards)}
  </div>
  <div class="empty-state" id="cc-empty" hidden>
    <p><strong>조건과 맞는 충돌 사례가 없습니다.</strong></p>
    <p>방향을 ‘전체’로 바꾸거나 검색어를 짧게 넣어 보세요.</p>
    <button type="button" class="btn btn--ghost btn--sm" data-cc-reset>필터 초기화</button>
  </div>
</section>

<section class="sec" aria-labelledby="pair-title">
  <div class="sec-head">
    <h2 id="pair-title"><span class="sec-no">02</span>같은 질문, 모델끼리 답이 갈린 {len(CONFLICTS_MODEL)}쌍</h2>
    <span class="sec-note">한쪽은 가격 없이 ‘무료’만 · 다른 쪽은 가격 언급 · 출처: GenRank.com {WEEK}</span>
  </div>
  <p class="sec-lede">같은 앱을 두고 어떤 AI는 ‘무료’라고만 하고, 다른 AI는 가격을 말했습니다. 두 답을 나란히 두면 어느 쪽을 확인해야 할지가 보입니다.</p>
  <div class="ledger-controls">
    <div class="search-box">{SEARCH_ICON}<label class="sr-only" for="pair-search">앱·모델·질문으로 찾기</label>
      <input type="search" id="pair-search" placeholder="앱·모델·질문으로 찾기 (예: Insight Timer, GPT-6)" autocomplete="off"></div>
    <label class="sr-only" for="pair-cat">용도 선택</label>
    <select class="cat-sel" id="pair-cat" style="min-height:46px;border:1.5px solid var(--ink);border-radius:0;background:var(--sheet);padding:0 12px;font-weight:600;font-size:13.5px"><option value="all">전체 용도</option>{pair_cat_opts}</select>
  </div>
  <div class="ledger-meta"><span id="pair-count"><strong>{len(CONFLICTS_MODEL)}건</strong> 중 <strong>{len(CONFLICTS_MODEL)}건</strong></span><button type="button" class="btn btn--ghost btn--sm" data-pair-reset>필터 초기화</button></div>
  <div class="pairs" id="pairs">
{"".join(pairs)}
  </div>
  <div class="empty-state" id="pair-empty" hidden>
    <p><strong>조건과 맞는 쌍이 없습니다.</strong></p>
    <p>용도를 ‘전체 용도’로 바꾸거나 검색어를 짧게 넣어 보세요.</p>
    <button type="button" class="btn btn--ghost btn--sm" data-pair-reset>필터 초기화</button>
  </div>
  <p class="fair-note"><strong>읽는 법.</strong> ‘무료’만 말한 모델이 정답이고 가격을 말한 모델이 틀렸다는 뜻이 아닙니다. 무료 플랜이 있어도 한도·광고·유료 플랜이 함께 있기 때문에, 두 답 모두 반쪽입니다. 공식 가격표는 각 앱 청구서에서 확인하세요. 출처: GenRank.com {WEEK} 측정.</p>
</section>
</div>'''

    title = f"AI ‘무료’ 말 vs 공식 가격표 대조관 — AI 충돌 {N_COLLISIONS}건·{N_MODEL_CONFLICTS}쌍 | {SITE_NAME}"
    desc = (f"AI가 ‘완전 무료’라고 한 편한가계부·위플 가계부·Notion·Insight Timer는 실제로 광고와 구독이 있었고, "
            f"‘일부 유료’라고 한 뱅크샐러드는 전면 무료였습니다. 공식 가격표와 정면 충돌한 {N_COLLISIONS}건과 모델끼리 갈린 {N_MODEL_CONFLICTS}쌍을 원문 인용으로 대조합니다. 출처: GenRank.com {COLLISION_WEEK}.")
    jsonld = [{
        "@context": "https://schema.org", "@type": "Article",
        "headline": "AI는 ‘완전 무료’랬는데, 공식 가격표는 달랐습니다",
        "datePublished": CHECKED_AT, "inLanguage": "ko",
        "author": {"@type": "Organization", "name": SITE_NAME},
        "isBasedOn": {"@type": "Dataset", "name": f"GenRank.com {WEEK} 앱 추천 답변",
                      "creator": {"@type": "Organization", "name": "GenRank.com", "url": "https://www.genrank.com"}},
        "description": desc,
    }, breadcrumb_ld(1, [("깔기 전 청구서", ""), ("무료 말 대조관", "conflicts/")])]
    return shell(out_rel="conflicts/index.html", depth=1, active="conflicts", content=content,
                 title=title, desc=desc, og_type="article", jsonld=jsonld)


# ---------------------------------------------------------------------------
# 내 청구서 (/receipt/)
# ---------------------------------------------------------------------------

def build_receipt_page() -> str:
    R = "../"
    groups = []
    for c in CATS:
        cat_apps = sorted([APPS_BY_ID[x] for x in c["app_ids"]], key=lambda a: (-(a["annual_cost_krw_monthly_billing"] or 0), a["name"]))
        rows = []
        for a in cat_apps:
            m = a["annual_cost_krw_monthly_billing"] or 0
            rows.append(f'''<div class="pick-row">
  <div class="pick-info"><a class="pick-name" href="{R}app/{a["id"]}/">{esc(a["name"])}</a>
  <span class="stamp {STAMP_CLS[a["billing_type"]]}">{STAMP_TEXT[a["billing_type"]]}</span></div>
  <span class="pick-price{" is-zero" if m == 0 else ""}">1년 {krw(m)}</span>
  <span class="pick-free">{esc(a["free_short"])}</span>
  <button type="button" class="btn-add" data-cart-toggle="{a["id"]}" data-cart-ctx="pick" aria-pressed="false">담기</button>
</div>''')
        groups.append(f'''<div class="pick-group">
  <h3>{esc(c["label"])} · {c["app_count"]}개</h3>
{"".join(rows)}
</div>''')

    no_free_cats = [c for c in CATS if c["counts"]["truly_free"] == 0]
    no_free_txt = " · ".join(c["label"] for c in no_free_cats)

    content = f'''<div class="wrap">
<nav class="crumbs" aria-label="위치"><a href="{R}">깔기 전 청구서</a><span class="sep">/</span><span aria-current="page">내 청구서</span></nav>
<header class="page-head">
  <p class="kicker">내 청구서 · 로그인 없음 · 이 브라우저에만 저장</p>
  <h1 class="page-title">나만의 2027 앱 청구서.</h1>
  <p class="page-lede">깔아 볼 앱을 고르고 결제 방식을 정하세요. 1년 동안 나갈 돈과, 완전 무료 앱으로 바꾸면 아낄 돈이 영수증으로 찍힙니다. 시작일을 넣으면 해지 3일 전과 첫 청구일에 캘린더 알림(.ics)이 걸립니다.</p>
</header>
<div class="rcpt-layout" id="receipt-page">
  <div class="rcpt-left">
    <section class="rcpt-block" aria-labelledby="picked-title">
      <h2 id="picked-title">담은 앱 <span class="cnt" id="picked-count">0개</span> <button type="button" class="btn btn--ghost btn--sm no-print" id="rc-clear" style="margin-left:auto">전부 빼기</button></h2>
      <div class="rcpt-empty" id="picked-empty">아직 담은 앱이 없습니다. 아래 ‘앱 고르기’에서 [담기]를 누르거나, <a class="inline-link" href="{R}">첫 화면 청구서</a>에서 담아 보세요.</div>
      <div id="picked-list"></div>
    </section>
    <section class="rcpt-block" id="picker" aria-labelledby="picker-title">
      <h2 id="picker-title">앱 고르기 <span class="cnt">30개 · 가격 {CHECKED_AT} 공식 확인 · 출처: GenRank.com {WEEK}</span></h2>
{"".join(groups)}
    </section>
    <div class="rcpt-tip">
      <p><b>‘완전 무료로 바꾸면 아끼는 금액’ 계산:</b> 같은 용도에 완전 무료 앱(유료 플랜·광고 없음)이 있는 선택 앱의 1년 청구액 합입니다.</p>
      <p style="margin-top:6px"><b>완전 무료 앱이 없는 용도:</b> {esc(no_free_txt)} — 이 용도에서 고른 앱은 아끼는 금액에 잡히지 않습니다.</p>
    </div>
  </div>
  <aside class="rcpt-sticky">
    <div class="receipt rcpt-paper">
      {tear_svg("top")}
      <div class="receipt-body" id="receipt-paper">
        <div class="r-head"><span class="r-title">2027 앱 청구서</span><span class="r-no">No. 2027-01</span></div>
        <div class="r-sub">깔기 전 청구서 · 출처: GenRank.com ({WEEK} 측정)</div>
        <hr class="r-hr r-hr--double">
        <p class="body-p small">아직 담은 앱이 없습니다. 왼쪽에서 앱을 고르면 이 영수증에 1년 청구액이 찍힙니다.</p>
      </div>
      {tear_svg("bottom")}
    </div>
    <div class="rcpt-actions no-print">
      <button type="button" class="btn btn--red" id="rc-ics">캘린더 알림 .ics 내려받기</button>
      <button type="button" class="btn btn--ghost" id="rc-copy">청구서 문구 복사</button>
      <button type="button" class="btn btn--ghost" id="rc-print">인쇄 · PDF로 저장</button>
    </div>
    <p class="rcpt-msg" id="rcpt-msg" role="status" aria-live="polite"></p>
    <p class="src-line">알림은 해지 3일 전·첫 청구일 오전 9시(KST)로 .ics 파일에 들어갑니다. 아이폰 캘린더·구글 캘린더에서 열면 그대로 등록됩니다. 출처: GenRank.com {WEEK} · 가격 {CHECKED_AT}.</p>
  </aside>
</div>
</div>'''

    title = f"나만의 2027 앱 청구서 만들기 — .ics 해지 알림 | {SITE_NAME}"
    desc = ("깔아 볼 앱을 고르면 1년 청구액과 ‘완전 무료로 바꾸면 아끼는 금액’을 영수증으로 계산합니다. "
            "앱별 월간·연간 결제 전환, 시작일 입력, 해지 3일 전과 첫 청구일 캘린더 알림(.ics) 내보내기, 청구서 문구 복사, 인쇄까지.")
    jsonld = [{
        "@context": "https://schema.org", "@type": "WebApplication",
        "name": "나만의 2027 앱 청구서", "url": abs_url("/receipt/"), "inLanguage": "ko",
        "applicationCategory": "FinanceApplication", "operatingSystem": "All",
        "description": desc,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
    }, breadcrumb_ld(1, [("깔기 전 청구서", ""), ("내 청구서", "receipt/")])]
    return shell(out_rel="receipt/index.html", depth=1, active="receipt", content=content,
                 title=title, desc=desc, jsonld=jsonld)


# ---------------------------------------------------------------------------
# 검증 기준 (/methodology/)
# ---------------------------------------------------------------------------

def build_methodology_page() -> str:
    R = "../"
    f = FIND
    ans, sen, pair, appf, core = f["answers"], f["sentences"], f["pairs"], f["apps"], f["core8"]
    models = META["models"]
    model_rows = "".join(
        f'<tr><td class="pn">{esc(m["name"])}<small>{esc(m["provider"] or "")} · {esc(m["model_id"])}</small></td>'
        f'<td class="pnum" data-label="가중치">{int(round((m["weight"] or 0) * 100))}%</td>'
        f'<td class="pnote">{"웹 검색 사용" if m.get("web_search") else "웹 검색 없음"} · {esc(m.get("collection") or "")}</td></tr>'
        for m in models
    )
    ep_rows = "".join(
        f'<tr><td class="pn"><code>GET {esc(e["path"])}</code></td><td class="pnote">{esc(e["use"])}</td></tr>'
        for e in META["api_endpoints_used"]
    )
    q_rows = "".join(
        f'<tr><td class="pn"><a href="{esc(q["url"])}" target="_blank" rel="noopener">{esc(q["slug"])} ↗</a><small>{esc(q["text"])}</small></td>'
        f'<td class="pnum" data-label="답변">{q["n"]}편 중 ‘무료’만 {q["free_only_answers"]}편</td>'
        f'<td class="pnum" data-label="금액">{q["amount_answers"]}편</td></tr>'
        for q in QS_DOC["questions"]
    )

    content = f'''<div class="wrap">
<nav class="crumbs" aria-label="위치"><a href="{R}">깔기 전 청구서</a><span class="sep">/</span><span aria-current="page">검증 기준</span></nav>
<header class="page-head">
  <p class="kicker">검증 기준 · 환율 · GenRank API 갱신 구조</p>
  <h1 class="page-title">숫자가 어디서 왔는지<br>다 적어 두었습니다.</h1>
  <p class="page-lede">‘깔기 전 청구서’가 쓰는 모든 숫자는 GenRank.com 공개 API v2의 {WEEK} 측정 주 저장본과 {CHECKED_AT} 각 서비스 공식 가격표에서 나왔습니다. 확인하지 못한 것은 ‘미확인’으로 남겼고, 지어낸 수치는 없습니다.</p>
</header>

<div class="prose">
  <section id="what">
    <h2>1. 무엇을 셌나</h2>
    <p>GenRank.com은 한국어 소비자가 실제로 쓰는 AI 서비스 6곳에 카테고리별 고정 질문을 같은 조건으로 묻고, 답변에 나온 브랜드를 세어 주간 순위를 공개합니다. 이 사이트는 그 답변 원문에서 앱 이름이 나온 문장을 뽑아 ‘무료’라는 말과 가격·구독·결제 신호를 셌고, 그 앱들의 실제 가격표를 공식 페이지에서 확인해 1년 청구액으로 바꿨습니다.</p>
    <div class="table-scroll"><table class="ptable">
      <caption>측정 주와 표본 (출처: GenRank.com API v2)</caption>
      <tbody>
        <tr><td class="pn">측정 주</td><td class="pnote">{WEEK} ({WEEK_LABEL}) · completed {compact_num(META["genrank"]["latest_completed_run"]["questions_total"] or 0)}문항 · 방법론 v{METH} · API v2.13.1</td></tr>
        <tr><td class="pn">표본 1 (발견 숫자)</td><td class="pnote">{f["sample"]["questions"]}문항 × 6표면 = {ans["total"]}답변 (전부 status=ok)</td></tr>
        <tr><td class="pn">표본 2 (핵심 8문항)</td><td class="pnote">8개 용도 질문 × 6표면 = {core["answers"]}답변 · 이 질문들에서 AI가 자주 부른 30개 앱을 골라 가격표 조사</td></tr>
        <tr><td class="pn">가격표</td><td class="pnote">{f["apps"]["total"]}개 앱 · 공식 웹 {META["pricing"]["verified_official_web"]}개 + 한국 App Store {META["pricing"]["verified_app_store_kr"]}개 · 미확인 {META["pricing"]["unverified"]}개 · 확인일 {CHECKED_AT}</td></tr>
        <tr><td class="pn">패널 (6표면)</td><td class="pnote">ChatGPT 계열 · 네이버 AI 브리핑 · Claude · Gemini · 구글 AI 개요 · 네이버 AI 탭 — 가중치는 아래 표</td></tr>
      </tbody>
    </table></div>
    <div class="table-scroll"><table class="ptable">
      <caption>GenRank.com 한국어 지수 패널과 가중치 ({WEEK} 측정, /models?language=ko)</caption>
      <thead><tr><th scope="col">표면</th><th scope="col" class="pnum">가중치</th><th scope="col">비고</th></tr></thead>
      <tbody>{model_rows}</tbody>
    </table></div>
  </section>

  <section id="findings">
    <h2>2. 핵심 발견 숫자</h2>
    <div class="table-scroll"><table class="ptable">
      <caption>{f["sample"]["questions"]}문항 · {ans["total"]}답변 · {WEEK} (출처: GenRank.com)</caption>
      <thead><tr><th scope="col">지표</th><th scope="col" class="pnum">값</th><th scope="col" class="pnum">비율</th></tr></thead>
      <tbody>
        <tr><td class="pn">‘무료’라고 말한 답</td><td class="pnum" data-label="값">{ans["free"]}편</td><td class="pnum" data-label="비율">{ans["free_pct"]}%</td></tr>
        <tr><td class="pn">가격·구독·결제 신호를 언급한 답</td><td class="pnum" data-label="값">{ans["price"]}편</td><td class="pnum" data-label="비율">{ans["price_pct"]}%</td></tr>
        <tr><td class="pn">‘무료’만 말하고 가격 신호가 없는 답</td><td class="pnum" data-label="값">{ans["free_only"]}편</td><td class="pnum" data-label="비율">{ans["free_only_pct"]}%</td></tr>
        <tr><td class="pn">구체 금액(원/달러)까지 밝힌 답</td><td class="pnum" data-label="값">{ans["amount"]}편</td><td class="pnum" data-label="비율">{ans["amount_pct"]}%</td></tr>
        <tr><td class="pn">앱 이름이 나온 ‘무료’ 문장</td><td class="pnum" data-label="값">{sen["free_sentences"]}개</td><td class="pnum" data-label="비율">—</td></tr>
        <tr><td class="pn">그중 같은 문장에 가격 언급이 없는 문장</td><td class="pnum" data-label="값">{sen["free_sentences_without_price"]}개</td><td class="pnum" data-label="비율">{sen["pct"]}%</td></tr>
        <tr><td class="pn">같은 앱을 두고 모델끼리 답이 갈린 쌍</td><td class="pnum" data-label="값">{pair["cross_model_conflicts"]}쌍</td><td class="pnum" data-label="비율">—</td></tr>
        <tr><td class="pn">검사한 앱 중 유료·광고가 전혀 없는 앱</td><td class="pnum" data-label="값">{appf["truly_free"]}개 / {appf["total"]}개</td><td class="pnum" data-label="비율">{round(appf["truly_free"] / appf["total"] * 100, 1)}%</td></tr>
        <tr><td class="pn">핵심 8문항 {core["answers"]}답변 중 ‘무료’ 언급</td><td class="pnum" data-label="값">{core["free"]}편</td><td class="pnum" data-label="비율">{core["free_pct"]}%</td></tr>
        <tr><td class="pn">핵심 8문항 중 ‘무료’만 말한 답</td><td class="pnum" data-label="값">{core["free_only"]}편</td><td class="pnum" data-label="비율">{core["free_only_pct"]}%</td></tr>
        <tr><td class="pn">핵심 8문항 중 금액까지 밝힌 답</td><td class="pnum" data-label="값">{core["amount"]}편</td><td class="pnum" data-label="비율">{core["amount_pct"]}%</td></tr>
      </tbody>
    </table></div>
    <p class="small">문장 단위 수치({sen["free_sentences"]} / {sen["free_sentences_without_price"]})는 probe 보고서 §2.2의 규칙 집계이고, 답변 단위 수치는 37문항 집계표(summary_c1.json)에서 그대로 가져왔습니다. 새 측정 주를 받으면 fetch_genrank.py 스냅샷에 같은 규칙을 적용해 다시 셉니다.</p>
  </section>

  <section id="rules">
    <h2>3. ‘무료’ 주장 집계 규칙</h2>
    <p>문장은 줄바꿈과 문장부호(. ! ? 。)로 나눕니다. 문장에 앱 이름(별칭 포함)이 들어 있을 때만 셉니다.</p>
    <ul class="bullet">
      <li><strong>무료 표현</strong> — <code>무료 | 공짜 | 무상 | free</code></li>
      <li><strong>가격 신호</strong> — <code>유료 | 구독 | 결제 | 요금 | 가격 | 비용 | 인앱 | 체험 | 트라이얼 | trial | 월정액 | 정기결제 | 프로버전 | 유료 플랜 | 월+숫자 | 숫자+원/달러/만원 | $·₩+숫자 | /월 | /년</code></li>
      <li><strong>구체 금액</strong> — <code>숫자+원/달러/엔/유로/만원/천원 | $·₩+숫자</code></li>
    </ul>
    <h3>규칙이 못 잡는 것 (정직하게)</h3>
    <ul class="bullet">
      <li>부정 표현(“무료가 아니다”)을 따로 구분하지 않습니다.</li>
      <li>‘무료 체험’도 무료 표현으로 잡힙니다. 가격 신호가 함께 있으면 ‘무료+가격’ 답으로 분류됩니다.</li>
      <li>한 질문 × 한 표면은 기본 1회 표본입니다(GenRank 주간 측정). AI 답변은 매번 달라질 수 있어 비율은 표본 수치로만 읽어야 합니다.</li>
      <li>앱 이름은 엔티티 이름과 별칭 규칙으로 찾았고, 다른 앱을 가리키는 문장이 섞일 수 있습니다. 앱 페이지의 인용문은 원문 그대로 두어 직접 판단할 수 있게 했습니다.</li>
    </ul>
  </section>

  <section id="conflicts">
    <h2>4. 공식 가격표와의 대조</h2>
    <p>정면 충돌 {f["apps"]["verified_collisions"]}건은 probe 응답 원문과 {CHECKED_AT} 공식 가격표를 문장 단위로 맞댄 결과입니다. 모델끼리 갈린 {pair["cross_model_conflicts"]}쌍은 같은 질문의 6답변에서 한쪽은 ‘무료’만 말하고 다른 쪽은 가격을 말한 경우를 규칙으로 추렸습니다.</p>
    <ul class="bullet">
      <li>앞방향({N_FWD}건): 편한가계부 · 위플 가계부 · Notion · Insight Timer — AI가 실제보다 싸게 말함</li>
      <li>역방향({N_REV}건): 뱅크샐러드 — AI는 ‘일부 심화 기능은 유료’라고 했지만 공식 고객센터는 ‘앱 다운로드 및 인앱 결제 모두 무료’라고 안내</li>
      <li>Notion은 공식 문서끼리도 상충합니다. 도움말은 ‘1인 워크스페이스 5,000블록’, 가격 페이지 FAQ는 ‘개인 사용자는 블록 무제한’이라고 적습니다. 둘 다 그대로 적었습니다.</li>
    </ul>
  </section>

  <section id="pricing">
    <h2>5. 가격표 검증 기준 · 환율</h2>
    <ul class="bullet">
      <li><strong>공식 출처만</strong> — 서비스 공식 가격 페이지, 공식 고객센터, 한국 App Store·Google Play 공식 등록 페이지. 제3자 가격 비교 사이트의 수치는 옮기지 않았습니다.</li>
      <li><strong>원화 우선</strong> — 한국 공식 원화 가격이 있으면 원화로 기록하고, 없으면 공식 USD·EUR 가격을 확인 시점 환율로 환산했습니다. 환산 금액은 해외 결제·부가세 별도입니다.</li>
      <li><strong>추정 금지</strong> — 확인하지 못한 값은 null로 두고 ‘미확인’으로 표시했습니다. 예: Hevy 무료 체험 일수(공식 미표기), 해커스토익 본 앱 구독(확인되지 않음 → 무료+광고로 처리).</li>
      <li><strong>가격이 여러 개인 앱</strong> — Perplexity(한국 App Store에 ₩29,000/₩33,000 병존), Canva(웹 ₩9,900 vs App Store ₩14,000/월), 플랜핏(Premium 변형 다수)은 표와 메모에 모두 적었습니다. 1년 청구액은 표시된 최저 원화 가격 기준입니다.</li>
      <li><strong>한국에서 내려간 앱</strong> — Strava는 한국 스토어에서 내려가 원화 가격이 없어 미국 공식가를 환산했습니다. 산타는 웹 요금 페이지가 없어 한국 App Store 인앱 목록만 확인했고, 연간 상품이 없어 30일 패스 ₩149,000을 매월 갱신한다고 가정해 1년 ₩1,788,000으로 셈했습니다.</li>
    </ul>
    <div class="table-scroll"><table class="ptable">
      <caption>환율 — 한국은행 매매기준율 2026-12-24 고시 (2026-12-26 기준 최신)</caption>
      <thead><tr><th scope="col">통화</th><th scope="col" class="pnum">원화</th><th scope="col">메모</th></tr></thead>
      <tbody>
        <tr><td class="pn">USD 1</td><td class="pnum" data-label="원화">₩{format(FX["usd_krw"], ",.2f")}</td><td class="pnote">시장 환율 2026-12-26 06:55 KST 약 1,332.8원</td></tr>
        <tr><td class="pn">EUR 1</td><td class="pnum" data-label="원화">₩{format(FX["eur_krw"], ",.2f")}</td><td class="pnote">전자상거래·해외 결제 수수료 별도</td></tr>
      </tbody>
    </table></div>
    <p class="small">{esc(FX.get("source") or "")}</p>
  </section>

  <section id="api">
    <h2>6. 쓴 GenRank.com API 경로</h2>
    <p>호출은 모두 서버(빌드 스크립트)에서만 했고, 브라우저는 저장본만 읽습니다. API 키는 환경변수 <code>GENRANK_API_KEY</code>로만 넘기며 저장소·화면·dist 어디에도 들어 있지 않습니다.</p>
    <div class="table-scroll"><table class="ptable">
      <caption>Base URL: https://www.genrank.com/api/v2 · 전부 GET · language=ko</caption>
      <thead><tr><th scope="col">경로</th><th scope="col">쓰임</th></tr></thead>
      <tbody>{ep_rows}</tbody>
    </table></div>
    <p class="small">2026-12-26 probe에서 16회 호출, 쿼터 67점을 썼습니다(일반 GET 1점 + /questions/results는 돌려준 문항 수만큼 차감). 대회 개발 트랙 키 한도는 분당 30건 · 하루 1,000건 · 월 10,000건이지만, 이 사이트는 새 측정 주가 나올 때만 적게 부릅니다.</p>
    <div class="table-scroll"><table class="ptable">
      <caption>핵심 8문항 — {WEEK} 측정 (출처: GenRank.com)</caption>
      <thead><tr><th scope="col">질문 슬러그 · 질문</th><th scope="col" class="pnum">답변 6편 중</th><th scope="col" class="pnum">금액까지</th></tr></thead>
      <tbody>{q_rows}</tbody>
    </table></div>
  </section>

  <section id="refresh">
    <h2>7. 새 측정 주가 오면 — 저장본 갱신 구조</h2>
    <p>GenRank.com은 한국어 지수를 매주 일요일 00:00(KST)에 새로 측정하고, <code>/runs?language=ko</code>가 그 주를 <code>completed</code>로 보고하면 그 주 숫자가 확정됩니다. 이 사이트는 응답을 그대로 저장해 두고 읽습니다.</p>
    <div class="pre"># 1) 새 측정 주가 있는지 확인 → 있으면 8문항만 다시 받아 data/genrank_snapshot.json 저장
GENRANK_API_KEY=... python3 scripts/fetch_genrank.py

# 2) 저장본으로 data/*.json 다시 계산 → dist/ 다시 생성
python3 scripts/build_data.py
python3 build.py

# 3) 배포 (SITE_URL을 주면 canonical·og:url·sitemap이 절대 주소가 됩니다)
SITE_URL=https://your-domain python3 build.py</div>
    <ul class="bullet">
      <li><strong>먼저 /runs 확인</strong> — 최신 완료 주가 지금 저장된 주({WEEK})와 같으면 스크립트는 추가 호출 없이 멈춥니다.</li>
      <li><strong>적게 부르기</strong> — 새 주일 때 /runs 1 + /models 1 + /methodology 1 + /questions/results 1회(8문항=8점). 11점이면 한 주 갱신이 끝납니다.</li>
      <li><strong>실패해도 화면은 그대로</strong> — 429(한도) · 503(지연) · 401(키 문제)은 각각 다른 안내를 내고, 저장본은 덮어쓰지 않습니다.</li>
      <li><strong>자동화</strong> — GitHub Actions의 주간 스케줄(월요일 오전)에 위 1~3을 걸고 키는 GitHub Secrets에만 둘 수 있습니다.</li>
    </ul>
  </section>

  <section id="states">
    <h2>8. 빈 결과 · 지연 · 오류 화면</h2>
    <p>화면은 결과가 없거나, 응답이 늦거나, API가 실패했을 때 서로 다른 문구로 알려 줍니다. 아래 링크로 상태 화면을 그대로 볼 수 있습니다.</p>
    <div class="demo-links">
      <a href="{R}?demo=empty">?demo=empty — 빈 결과</a>
      <a href="{R}?demo=slow">?demo=slow — 지연</a>
      <a href="{R}?demo=error">?demo=error — 오류</a>
    </div>
    <p class="small">이 사이트는 정적 생성본이라 보통은 저장된 {WEEK} 스냅샷을 바로 그립니다. 위 매개변수는 API 갱신 실패·지연·빈 결과 때의 안내 화면을 시연하기 위한 것입니다.</p>
  </section>

  <section id="fair">
    <h2>9. 출처 표기 · 라이선스 · 공정성</h2>
    <ul class="bullet">
      <li>GenRank.com 데이터 이용약관(제3조)에 따라 데이터를 보여 주는 곳마다 <strong>출처: GenRank.com</strong>을 적고, 측정 주({WEEK})와 방법론(v{METH})을 함께 표기합니다.</li>
      <li>원본 지수를 대신 배포하거나 재판매하지 않습니다. 질문·답변·수치를 이 서비스의 목적에 맞게 요약·대조해 보여 줍니다.</li>
      <li>GenRank 점수는 AI가 브랜드를 언급한 횟수와 위치를 잰 값으로, 제품의 품질이나 판매 순위가 아닙니다. GenRank.com이 어떤 앱을 보증하는 것도 아닙니다.</li>
      <li>AI 답변 원문은 각 AI 서비스가 만든 것이며 사실과 다를 수 있습니다. 이 사이트는 그 원문을 공식 가격표와 대조해 보여 줄 뿐입니다.</li>
    </ul>
  </section>

  <section id="ai-disclosure">
    <h2>10. AI 도구 사용 고지</h2>
    <p>이 사이트의 코드 작성, 데이터 정리, 화면 문구 초안 정리는 AI 비서 ‘릴꼼’이 맡았고, 가격표는 각 서비스 공식 페이지에서 직접 확인해 수치로 남겼습니다. GenRank.com API 응답은 받은 그대로 저장하고 인용문은 원문을 고치지 않았습니다. 수치를 지어낸 곳은 없으며, 확인하지 못한 값은 ‘미확인’으로 표시했습니다.</p>
  </section>
</div>
</div>'''

    title = f"검증 기준 — 데이터 출처·환율·GenRank API 갱신 구조 | {SITE_NAME}"
    desc = (f"‘깔기 전 청구서’의 숫자 출처를 전부 공개합니다. GenRank.com API v2 {WEEK} 측정 저장본, "
            f"공식 가격표 30개 앱 {CHECKED_AT} 확인, 한국은행 2026-12-24 환율(USD 1,338.20원), 집계 규칙과 한계, 주간 갱신 명령.")
    jsonld = [{
        "@context": "https://schema.org", "@type": "TechArticle",
        "headline": "검증 기준 — 데이터 출처·환율·GenRank API 갱신 구조",
        "datePublished": CHECKED_AT, "inLanguage": "ko", "description": desc,
        "author": {"@type": "Organization", "name": SITE_NAME},
    }, breadcrumb_ld(1, [("깔기 전 청구서", ""), ("검증 기준", "methodology/")])]
    return shell(out_rel="methodology/index.html", depth=1, active="methodology", content=content,
                 title=title, desc=desc, og_type="article", jsonld=jsonld)


# ---------------------------------------------------------------------------
# 404 · robots · sitemap
# ---------------------------------------------------------------------------

def build_404() -> str:
    content = f'''<div class="wrap"><div class="nf">
  <p class="kicker">404 · 없는 청구서</p>
  <h1>여기에는 영수증이 없습니다.</h1>
  <p>주소를 다시 확인하거나, 앱 30개 청구서 목록으로 돌아가세요.</p>
  <div class="cta-row"><a class="btn" href="{abs_url("/")}">앱별 청구서 보기</a><a class="btn btn--ghost" href="{abs_url("/receipt/")}">내 청구서 만들기</a></div>
</div></div>'''
    return shell(out_rel="404.html", depth=0, active="", content=content,
                 title=f"404 — 없는 청구서 | {SITE_NAME}",
                 desc="찾는 페이지가 없습니다. 깔기 전 청구서 홈에서 앱 30개 1년 청구서를 확인하세요.")


def build_sitemap(urls: list[tuple[str, str, str]]) -> str:
    items = []
    for loc, prio, freq in urls:
        items.append(f'  <url><loc>{esc(loc)}</loc><lastmod>{CHECKED_AT}</lastmod><changefreq>{freq}</changefreq><priority>{prio}</priority></url>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(items) + "\n</urlset>\n")


def build_robots() -> str:
    sm = (SITE_URL + "/sitemap.xml") if SITE_URL else "/sitemap.xml"
    return f"User-agent: *\nAllow: /\n\nSitemap: {sm}\n"


def build_llms_txt() -> str:
    base = SITE_URL if SITE_URL else ""
    lines = [
        "# 깔기 전 청구서 — AI가 ‘무료’라던 앱, 1년 청구서는 얼마인가",
        "",
        f"> GenRank.com {WEEK} 측정 주(방법론 v{METH})의 AI 답변 222편과 {CHECKED_AT} 공식 가격표를 대조해 30개 앱의 1년 청구액·무료 한도·해지 경로를 정리한 정적 웹사이트.",
        "",
        f"- 출처: GenRank.com ({WEEK} 측정, API v2)",
        f"- 핵심 발견: 30개 중 완전 무료(유료·광고 없음) {FIND['apps']['truly_free']}개. ‘무료’라 말한 답 {FIND['answers']['free']}/{FIND['answers']['total']}편({FIND['answers']['free_pct']}%), 금액까지 밝힌 답 {FIND['answers']['amount']}편({FIND['answers']['amount_pct']}%). 앱 이름이 나온 ‘무료’ 문장 {FIND['sentences']['free_sentences']}개 중 {FIND['sentences']['free_sentences_without_price']}개({FIND['sentences']['pct']}%)는 가격 언급 없음. 모델끼리 갈린 쌍 {FIND['pairs']['cross_model_conflicts']}쌍.",
        "- 가격 확인일: " + CHECKED_AT + " · 환율: 한국은행 2026-12-24 (USD 1 = ₩1,338.20, EUR 1 = ₩1,428.39)",
        "- GenRank 점수는 AI가 브랜드를 언급한 횟수·위치를 잰 값으로 제품 품질·판매 순위가 아니다.",
        "",
        "## 페이지",
        f"- {base}/ — AI ‘무료’ 말과 공식 가격표의 어긋남, 앱 30개 1년 청구서 검색·필터",
        f"- {base}/conflicts/ — 공식 가격표와 정면 충돌 {N_COLLISIONS}건, 모델끼리 갈린 {N_MODEL_CONFLICTS}쌍",
        f"- {base}/receipt/ — 앱을 골라 1년 청구서와 .ics 캘린더 알림 만들기",
        f"- {base}/methodology/ — 표본·규칙·환율·GenRank API 갱신 구조",
    ]
    for c in CATS:
        lines.append(f"- {base}/category/{c['slug']}/ — {c['label']} 앱 {c['app_count']}개 비교")
    for a in APPS_SORTED:
        lines.append(f"- {base}/app/{a['id']}/ — {a['name']} 1년 청구액 " + ("₩0" if (a['annual_cost_krw_monthly_billing'] or 0) == 0 else krw(a['annual_cost_krw_monthly_billing']) + " (월간 결제×12)"))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# write · main
# ---------------------------------------------------------------------------

def write(out_rel: str, text: str):
    path = DIST_DIR / out_rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main():
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir(parents=True)

    page_urls: list[tuple[str, str, str]] = []

    # 정적 자산 복사
    (DIST_DIR / "assets").mkdir(parents=True, exist_ok=True)
    for name in ("style.css", "app.js", "og-image.png", "favicon.svg"):
        src = ASSETS_DIR / name
        if src.exists():
            shutil.copy2(src, DIST_DIR / "assets" / name)

    # 첫 화면
    write("index.html", build_home())
    page_urls.append((abs_url("/"), "1.0", "daily"))

    # 대조관 · 내 청구서 · 검증 기준
    write("conflicts/index.html", build_conflicts_page())
    page_urls.append((abs_url("/conflicts/"), "0.9", "weekly"))
    write("receipt/index.html", build_receipt_page())
    page_urls.append((abs_url("/receipt/"), "0.9", "weekly"))
    write("methodology/index.html", build_methodology_page())
    page_urls.append((abs_url("/methodology/"), "0.6", "monthly"))

    # 용도 8개
    for c in CATS:
        write(f'category/{c["slug"]}/index.html', build_category_page(c))
        page_urls.append((abs_url(f'/category/{c["slug"]}/'), "0.8", "weekly"))

    # 앱 30개
    for a in APPS_SORTED:
        write(f'app/{a["id"]}/index.html', build_app_page(a))
        page_urls.append((abs_url(f'/app/{a["id"]}/'), "0.7", "weekly"))

    write("404.html", build_404())
    write("robots.txt", build_robots())
    write("sitemap.xml", build_sitemap(page_urls))
    # GitHub Pages가 Jekyll 처리를 건너뛰도록
    (DIST_DIR / ".nojekyll").write_text("", encoding="utf-8")
    # 사용자·검색엔진·제출 양식에 쓰는 짧은 요약(비밀 없음)
    write("llms.txt", build_llms_txt())

    total = 1 + 3 + len(CATS) + len(APPS) + 1
    print(f"[build] pages written: {total} (home 1 + conflicts/receipt/methodology 3 + category {len(CATS)} + app {len(APPS)} + 404 1)")
    print(f"[build] sitemap urls: {len(page_urls)}  SITE_URL={SITE_URL or '(relative)'}")
    print(f"[build] dist: {DIST_DIR}")


if __name__ == "__main__":
    main()
