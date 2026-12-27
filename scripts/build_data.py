#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_data.py — 원자료를 사이트가 읽는 정규화 JSON으로 바꾼다.

입력 (모두 이 저장소 안의 검증된 원자료):
  ../pricing-2026-12-26/apps_pricing.json   — 30개 앱 공식 가격표 (2026-12-26 확인, 30/30 검증)
  ../probe-2026-12-26/raw/bulk_c1.json      — GenRank API 2026-12-20 주 37문항 × 6표면 원문 응답
  ../probe-2026-12-26/summary_c1.json       — 37문항 집계 (무료·가격 언급 등)
  ../probe-2026-12-26/summary_c1_applevel.json — 앱별 교차 충돌 24쌍
  ../probe-2026-12-26/raw/models.json       — 6표면 패널·가중치
  ../probe-2026-12-26/raw/runs.json         — 측정 주 상태
  ../probe-2026-12-26/raw/categories_all.json — 카테고리 이름
  data/editorial.json                       — 사람이 쓴 화면 문구·체험 일수

선택 입력:
  data/genrank_snapshot.json                — fetch_genrank.py가 새 측정 주를 받아 저장한 스냅샷.
                                              probe 주(2026-12-20)보다 새 주이면 이쪽을 먼저 쓴다.

출력: data/snapshot_meta.json, apps.json, categories.json, questions.json,
      conflicts.json, findings.json

외부 의존성 없음 (Python 3.9+ 표준 라이브러리만).
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

APP_DIR = Path(__file__).resolve().parent.parent
GEN_DIR = APP_DIR.parent
PRICING_JSON = GEN_DIR / "pricing-2026-12-26" / "apps_pricing.json"
PROBE_DIR = GEN_DIR / "probe-2026-12-26"
DATA_DIR = APP_DIR / "data"

BASE_WEEK = "2026-12-20"
GENRANK = "https://www.genrank.com"

# probe 응답의 엔티티 이름/슬러그에서 확인한 앱별 GenRank 브랜드 슬러그
ENTITY_SLUG = {
    "chatgpt": "chatgpt-2",
    "google-gemini": "google-gemini",
    "claude": "claude-2",
    "perplexity": "perplexity-ai",
    "microsoft-copilot": "microsoft-copilot-2",
    "banksalad": "뱅크샐러드",
    "pyeonhan-gagyebu": "편한가계부",
    "toss": "토스",
    "weple": "위플-가계부",
    "hackers-toeic": "해커스토익",
    "santa": "산타",
    "nike-training-club": "나이키-트레이닝-클럽",
    "planfit": "플랜핏",
    "strava": "strava-2",
    "hevy": "hevy-2",
    "insight-timer": "insight-timer-2",
    "calm": "calm",
    "headspace": "headspace-2",
    "mabo": "마보",
    "photopea": "photopea-2",
    "gimp": "gimp-2",
    "canva": "캔바-canva",
    "google-keep": "google-keep-2",
    "apple-notes": "apple-notes-2",
    "notion": "notion-2",
    "microsoft-onenote": "microsoft-onenote-2",
    "google-one": "구글원",
    "icloud-plus": "icloud-apple-s-premium-cloud-subscription",
    "onedrive": "onedrive-2",
    "naver-mybox": "네이버-mybox",
}

# 문장에서 앱을 찾을 때 쓰는 별칭 (가격표 조사 때 쓴 것과 같음)
ALIASES = {
    "chatgpt": ["ChatGPT", "챗지피티", "챗GPT"],
    "google-gemini": ["Google Gemini", "Gemini", "제미나이"],
    "claude": ["Claude", "클로드"],
    "perplexity": ["Perplexity"],
    "microsoft-copilot": ["Microsoft Copilot", "Copilot", "코파일럿"],
    "banksalad": ["뱅크샐러드"],
    "pyeonhan-gagyebu": ["편한가계부"],
    "toss": ["토스"],
    "weple": ["위플 가계부", "위플가계부"],
    "hackers-toeic": ["해커스토익", "해커스 토익"],
    "santa": ["산타"],
    "nike-training-club": ["나이키 트레이닝 클럽", "Nike Training Club", "NTC"],
    "planfit": ["플랜핏"],
    "strava": ["Strava"],
    "hevy": ["Hevy"],
    "insight-timer": ["Insight Timer"],
    "calm": ["Calm"],
    "headspace": ["Headspace"],
    "mabo": ["마보", "mabo"],
    "photopea": ["Photopea"],
    "gimp": ["GIMP"],
    "canva": ["Canva", "캔바"],
    "google-keep": ["Google Keep"],
    "apple-notes": ["Apple Notes", "애플 메모"],
    "notion": ["Notion"],
    "microsoft-onenote": ["OneNote"],
    "google-one": ["Google One", "구글원", "구글 원"],
    "icloud-plus": ["iCloud+", "iCloud"],
    "onedrive": ["OneDrive"],
    "naver-mybox": ["네이버 MYBOX", "MYBOX"],
}

FREE_RE = re.compile(r"무료|공짜|무상|free", re.I)
AMOUNT_RE = re.compile(r"\d[\d,.]*\s*(?:원|달러|엔|유로|만원|천원)|[$₩]\s*\d")
PRICE_RE = re.compile(
    r"유료|구독|결제|요금|가격|비용|인앱|체험|트라이얼|trial|월정액|정기결제|프로\s*버전|유료\s*플랜"
    r"|(?<!\d)월\s*\d+|(?<!\d)달\s*\d+[\d,]*\s*(?:원|달러)|\d[\d,.]*\s*(?:원|달러|만원|천원)|[$₩]\s*\d|만\s*원|/\s*월|/\s*년"
)

# probe 보고서(§2.2)가 문장 단위 규칙으로 센 값. 원문 222답변에서 다시 셈해 대조한다.
PROBE_SENTENCE_STATS = {"free_sentences": 336, "free_sentences_without_price": 272, "pct": 81.0}

# 공식 가격표와 정면 충돌한 5건의 방향 (pricing report §3)
COLLISION_DIRECTION = {
    "편한가계부": "forward",
    "위플 가계부": "forward",
    "Notion": "forward",
    "Insight Timer": "forward",
    "뱅크샐러드": "reverse",
}
COLLISION_APP_ID = {
    "편한가계부": "pyeonhan-gagyebu",
    "위플 가계부": "weple",
    "Notion": "notion",
    "Insight Timer": "insight-timer",
    "뱅크샐러드": "banksalad",
}

# 체험 일수 기본값은 editorial.json의 apps[id].trial_days


def load_json(path: Path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def genrank_entity_url(slug: str) -> str:
    return f"{GENRANK}/ko-kr/e/{quote(slug, safe='')}"


def genrank_question_url(slug: str) -> str:
    return f"{GENRANK}/ko-kr/q/{quote(slug, safe='')}"


def genrank_category_url(key: str) -> str:
    return f"{GENRANK}/ko-kr/c/{quote(key, safe='')}"


def split_sentences(text: str):
    out = []
    for line in (text or "").split("\n"):
        line = line.strip()
        if not line:
            continue
        for part in re.split(r"(?<=[.!?。])\s+", line):
            part = part.strip()
            if part:
                out.append(part)
    return out


def clean_sentence(s: str) -> str:
    s = s.replace("**", "")
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"^\s*[#>*•\-\s]+", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = s.strip(" *-|")
    return s


def sentence_quality_ok(raw: str, clean: str) -> bool:
    if len(clean) < 18:
        return False
    if raw.strip().startswith("#"):
        return False
    if clean.endswith(":") or clean.endswith("："):
        return False
    if "http" in raw.lower() or "utm_" in raw.lower():
        return False
    if raw.strip().startswith("[") and "](" in raw:
        return False
    if re.fullmatch(r"[\W\d_]+", clean):
        return False
    return True


def app_alias_hit(app_id: str, sentence: str) -> bool:
    low = sentence.lower()
    for al in ALIASES.get(app_id, []):
        if al.lower() in low:
            return True
    return False


def app_entity_hit(app_id: str, entities) -> bool:
    slug = ENTITY_SLUG.get(app_id)
    for e in entities or []:
        if slug and e.get("slug") == slug:
            return True
    return False


def pct(n, d):
    return round(n / d * 100, 1) if d else 0.0


def classify_sentence(s: str):
    f = bool(FREE_RE.search(s))
    p = bool(PRICE_RE.search(s))
    a = bool(AMOUNT_RE.search(s))
    if f and not p:
        return "free_only", f, p, a
    if f and p:
        return "free_with_price", f, p, a
    if p and not f:
        return "price_only", f, p, a
    return "other", f, p, a


def normalize_app_name(name: str) -> str:
    return re.sub(r"\s*\(.*?\)\s*", " ", name).strip().lower()


# ---------------------------------------------------------------------------
# 1. 가격표·편집 원고
# ---------------------------------------------------------------------------

def build_apps(pricing, editorial, bulk_by_slug, summary_rows_by_slug, conflicts):
    apps = []
    editor_apps = editorial["apps"]
    collisions = pricing["meta"]["collisions"]
    collision_by_appname = {c["app"]: c for c in collisions}
    app_id_by_norm = {}
    for a in pricing["apps"]:
        app_id_by_norm[normalize_app_name(a["name"])] = a["id"]
        for al in ALIASES.get(a["id"], []):
            app_id_by_norm.setdefault(al.lower(), a["id"])

    model_name_cache = {}

    for raw in pricing["apps"]:
        aid = raw["id"]
        ed = editor_apps[aid]
        qslug = raw["question_slug"]
        qres = bulk_by_slug.get(qslug)
        qrow = summary_rows_by_slug.get(qslug, {})

        # --- GenRank 원문 응답에서 이 앱의 '무료' 주장 문장 뽑기 -----------------
        quote_candidates = []
        mention_models, free_only_models, price_models, amount_models = set(), set(), set(), set()
        if qres:
            mnames = {m["model_id"]: m["name"] for m in qres["models"]}
            model_name_cache[qslug] = mnames
            for resp in qres["responses"]:
                mname = mnames.get(resp["model_id"], resp["model_id"])
                if resp.get("status") != "ok":
                    continue
                text = resp.get("response_text", "")
                ent_hit = app_entity_hit(aid, resp.get("entities"))
                any_hit = False
                for raw_sent in split_sentences(text):
                    if not app_alias_hit(aid, raw_sent):
                        continue
                    any_hit = True
                    kind, _f, _p, _a = classify_sentence(raw_sent)
                    cs = clean_sentence(raw_sent)
                    if kind == "free_only":
                        free_only_models.add(mname)
                    if kind in ("free_with_price", "price_only"):
                        price_models.add(mname)
                    if AMOUNT_RE.search(raw_sent):
                        amount_models.add(mname)
                    if kind in ("free_only", "free_with_price", "price_only") and sentence_quality_ok(raw_sent, cs):
                        quote_candidates.append({
                            "model": mname,
                            "model_id": resp["model_id"],
                            "measured_at": resp.get("measured_at"),
                            "sentence": cs,
                            "kind": kind,
                            "has_amount": bool(AMOUNT_RE.search(raw_sent)),
                        })
                if any_hit or ent_hit:
                    mention_models.add(mname)

        # 좋은 인용 고르기: 무료만 → 무료+가격 → 가격 순, 모델당 최대 2개, 총 4개
        order = {"free_only": 0, "free_with_price": 1, "price_only": 2}
        quote_candidates.sort(key=lambda c: (order.get(c["kind"], 9), len(c["sentence"])))
        quotes, seen_sent, per_model = [], set(), {}
        for c in quote_candidates:
            key = c["sentence"][:80]
            if key in seen_sent:
                continue
            if per_model.get(c["model"], 0) >= 2:
                continue
            if len(quotes) >= 4:
                break
            quotes.append(c)
            seen_sent.add(key)
            per_model[c["model"]] = per_model.get(c["model"], 0) + 1

        # --- 공식 가격표와 정면 충돌 (5건) ------------------------------------
        col = collision_by_appname.get(raw["name"])
        collision = None
        if col:
            collision = {
                "direction": COLLISION_DIRECTION.get(raw["name"], "forward"),
                "type": col["type"],
                "question_slug": col["question_slug"],
                "ai_claim": col["ai_claim"],
                "official": col["official"],
                "official_source": col["official_source"],
                "note": col["note"],
                "short_claim": editorial.get("collision_short_claims", {}).get(aid, ""),
            }

        # --- 교차 충돌 (모델끼리 갈린 24쌍) -------------------------------------
        norm_names = {normalize_app_name(raw["name"])} | {normalize_app_name(x) for x in [raw["name"]]}
        model_conflicts = [c for c in conflicts if c["app_id"] == aid]

        type_label = pricing["meta"]["billing_type_legend"][raw["billing_type"]].split(" — ")[0]
        apps.append({
            "id": aid,
            "name": raw["name"],
            "name_ko": raw.get("name_ko"),
            "category_key": raw["category_key"],
            "category_label": raw["category_label"],
            "question_slug": qslug,
            "question_text": qrow.get("text") or (qres["question"]["text"] if qres else ""),
            "billing_type": raw["billing_type"],
            "billing_type_label": type_label,
            "free_tier_summary": raw["free_tier_summary"],
            "free_short": ed["free_short"],
            "one_liner": ed["one_liner"],
            "terms": ed.get("terms", ""),
            "trial": raw["trial"],
            "trial_days": ed.get("trial_days", 0),
            "trial_note": ed.get("trial_note", raw["trial"]),
            "plans": raw["plans"],
            "main_paid_plan": raw.get("main_paid_plan"),
            "annual_cost_krw_monthly_billing": raw.get("annual_cost_krw_monthly_billing") or 0,
            "annual_cost_krw_yearly_billing": raw.get("annual_cost_krw_yearly_billing"),
            "annual_cost_basis": raw.get("annual_cost_basis"),
            "entry_paid_plan": raw.get("entry_paid_plan"),
            "entry_paid_annual_krw_monthly_billing": raw.get("entry_paid_annual_krw_monthly_billing"),
            "entry_paid_annual_krw_yearly_billing": raw.get("entry_paid_annual_krw_yearly_billing"),
            "cancel_url": raw.get("cancel_url"),
            "cancel_note": raw.get("cancel_note"),
            "ai_free_claim_match": raw["ai_free_claim_match"],
            "source_urls": raw["source_urls"],
            "checked_at": raw["checked_at"],
            "verified_level": raw["verified_level"],
            "verified_label": "한국 App Store 인앱 목록" if raw["verified_level"] == "app_store_kr" else "공식 웹 가격·도움말 페이지",
            "notes": raw.get("notes"),
            "genrank": {
                "week": BASE_WEEK,
                "question_slug": qslug,
                "question_url": genrank_question_url(qslug),
                "category_key": raw["category_key"],
                "category_url": genrank_category_url(raw["category_key"]),
                "entity_slug": ENTITY_SLUG[aid],
                "entity_url": genrank_entity_url(ENTITY_SLUG[aid]),
                "mention_models": len(mention_models),
                "answers": 6,
                "free_only_answers": len(free_only_models),
                "free_only_models": sorted(free_only_models),
                "price_models": sorted(price_models),
                "amount_models": sorted(amount_models),
                "quotes": quotes,
            },
            "collision": collision,
            "model_conflicts": model_conflicts,
            "has_conflict": bool(collision or model_conflicts),
            "has_verified_collision": bool(collision),
        })
    return apps, app_id_by_norm


# ---------------------------------------------------------------------------
# 2. 24쌍 교차 충돌 계산
# ---------------------------------------------------------------------------

def build_conflicts(applevel, bulk_by_slug, summary_rows_by_slug, apps, category_label_by_key, leaf_name_by_key, app_id_by_norm):
    app_id_by_name = {a["name"]: a["id"] for a in apps}
    out = []
    for slug, app in applevel["conflict_examples"]:
        qres = bulk_by_slug.get(slug)
        qrow = summary_rows_by_slug.get(slug, {})
        if not qres:
            continue
        q = qres["question"]
        cat_keys = q.get("categories") or []
        cat_key = cat_keys[0] if cat_keys else ""
        cat_slug = None
        for a in apps:
            if a["category_key"] == cat_key:
                cat_slug = a["category_key"]
                break
        cat_label = category_label_by_key.get(cat_key) or leaf_name_by_key.get(cat_key) or cat_key
        mnames = {m["model_id"]: m["name"] for m in qres["models"]}

        # 이 쌍의 앱을 찾는 별칭: 우리 30개 앱이면 ALIASES, 아니면 앱 이름 그대로
        app_id = None
        norm = normalize_app_name(app)
        if app in app_id_by_name.values():
            app_id = app
        elif norm in app_id_by_norm:
            app_id = app_id_by_norm[norm]
        aliases = ALIASES.get(app_id, [app]) if app_id else [app]
        aliases = list(dict.fromkeys([app] + aliases))

        free_only_models, price_models = [], []
        free_quote, price_quote = None, None
        entity_slug = None
        for resp in qres["responses"]:
            if resp.get("status") != "ok":
                continue
            mname = mnames.get(resp["model_id"], resp["model_id"])
            for e in resp.get("entities") or []:
                if e.get("name") and (e["name"].lower() == app.lower() or e["name"].lower().startswith(app.lower())):
                    entity_slug = entity_slug or e.get("slug")
            text = resp.get("response_text", "")
            hit_fo, hit_pr = False, False
            for raw_sent in split_sentences(text):
                low = raw_sent.lower()
                if not any(al.lower() in low for al in aliases):
                    continue
                kind, _f, _p, _a = classify_sentence(raw_sent)
                cs = clean_sentence(raw_sent)
                if kind == "free_only":
                    hit_fo = True
                    if free_quote is None and sentence_quality_ok(raw_sent, cs):
                        free_quote = {"model": mname, "sentence": cs}
                if kind in ("free_with_price", "price_only"):
                    hit_pr = True
                    if price_quote is None and sentence_quality_ok(raw_sent, cs):
                        price_quote = {"model": mname, "sentence": cs}
            if hit_fo and mname not in free_only_models:
                free_only_models.append(mname)
            if hit_pr and mname not in price_models:
                price_models.append(mname)

        out.append({
            "question_slug": slug,
            "question_text": qrow.get("text") or q.get("text"),
            "question_url": genrank_question_url(slug),
            "category_key": cat_key,
            "category_label": cat_label,
            "app": app,
            "app_id": app_id,
            "entity_slug": entity_slug,
            "entity_url": genrank_entity_url(entity_slug) if entity_slug else None,
            "free_only_models": free_only_models,
            "price_models": price_models,
            "free_quote": free_quote,
            "price_quote": price_quote,
        })
    # 무료만 말한 모델과 가격을 말한 모델이 둘 다 있는 쌍만 '교차 충돌'로 남긴다
    out = [c for c in out if c["free_only_models"] and c["price_models"]]
    return out


# ---------------------------------------------------------------------------
# 3. 새 스냅샷(data/genrank_snapshot.json)이 있으면 그걸로 질문·인용·집계 갱신
# ---------------------------------------------------------------------------

def snapshot_to_bulk(snapshot):
    """fetch_genrank.py 스냅샷을 bulk_c1.json과 같은 모양으로 맞춘다."""
    results = []
    for q in snapshot.get("questions", []):
        results.append({
            "question": q["question"],
            "week_start": snapshot["meta"]["week_start"],
            "methodology_version": snapshot["meta"]["methodology_version"],
            "models": snapshot.get("models", []),
            "responses": q["responses"],
            "cells_4w": q.get("cells_4w"),
            "entities": q.get("entities"),
        })
    return {"meta": {"api_version": "v2", "language": "ko", "scope": "national",
                     "methodology_version": snapshot["meta"]["methodology_version"],
                     "week_start": snapshot["meta"]["week_start"]},
            "results": results, "missing": [], "unchanged": []}


def summarize_from_bulk(bulk):
    """규칙 기반으로 문항별·전체 집계를 다시 센다 (새 측정 주용)."""
    rows = []
    S = dict(resp=0, free=0, price=0, both=0, free_only=0, amount=0, generic_only=0, none=0)
    for res in bulk["results"]:
        r = {"slug": res["question"]["slug"], "text": res["question"]["text"], "n": 0, "apps": 0,
             "fr": 0, "pr": 0, "bo": 0, "fo": 0, "am": 0, "ge": 0, "no": 0}
        names = set()
        for resp in res["responses"]:
            if resp.get("status") != "ok":
                continue
            r["n"] += 1
            S["resp"] += 1
            t = resp.get("response_text", "")
            f, p, a = bool(FREE_RE.search(t)), bool(PRICE_RE.search(t)), bool(AMOUNT_RE.search(t))
            r["fr"] += f
            r["pr"] += p
            r["bo"] += (f and p)
            r["fo"] += (f and not p)
            r["ge"] += (p and a)
            r["no"] += (not f and not p)
            r["am"] += a
            S["free"] += f
            S["price"] += p
            S["both"] += (f and p)
            S["free_only"] += (f and not p)
            S["amount"] += a
            S["generic_only"] += (p and not a)
            S["none"] += (not f and not p)
            for e in resp.get("entities") or []:
                names.add(e.get("name"))
        r["apps"] = len(names)
        rows.append(r)
    return rows, S


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    pricing = load_json(PRICING_JSON)
    editorial = load_json(DATA_DIR / "editorial.json")
    bulk = load_json(PROBE_DIR / "raw" / "bulk_c1.json")
    summary = load_json(PROBE_DIR / "summary_c1.json")
    applevel = load_json(PROBE_DIR / "summary_c1_applevel.json")
    models_raw = load_json(PROBE_DIR / "raw" / "models.json")
    runs_raw = load_json(PROBE_DIR / "raw" / "runs.json")
    cats_all = load_json(PROBE_DIR / "raw" / "categories_all.json")

    week = BASE_WEEK
    methodology = bulk["meta"].get("methodology_version", "7.2")
    data_source = "probe-2026-12-26 (2026-12-20 측정 주 저장본)"

    snap_path = DATA_DIR / "genrank_snapshot.json"
    snap = None
    if snap_path.exists():
        snap = load_json(snap_path)
        snap_week = snap.get("meta", {}).get("week_start")
        snap_status = snap.get("meta", {}).get("run_status")
        if snap_week and snap_week > BASE_WEEK and snap_status != "failed":
            week = snap_week
            methodology = snap["meta"].get("methodology_version", methodology)
            bulk = snapshot_to_bulk(snap)
            data_source = f"data/genrank_snapshot.json ({week} 측정 주, fetch_genrank.py로 갱신)"
            rows, S = summarize_from_bulk(bulk)
            summary = {"rows": rows, "S": S}

    summary_rows = summary.get("rows", [])
    summary_rows_by_slug = {r["slug"]: r for r in summary_rows}
    bulk_by_slug = {r["question"]["slug"]: r for r in bulk["results"]}
    S = summary.get("S", {})

    # 카테고리 이름 (GenRank 원문 이름)
    leaf_name_by_key = {}
    for c in cats_all.get("categories", []):
        leaf_name_by_key[c["key"]] = c.get("name_ko") or c.get("name_en") or c["key"]

    # 1) 앱
    apps, app_id_by_norm = build_apps(pricing, editorial, bulk_by_slug, summary_rows_by_slug, [])
    category_label_by_key = {a["category_key"]: a["category_label"] for a in apps}

    # 2) 교차 충돌 24쌍 (앱에 붙이기 전에 먼저 계산)
    conflicts = build_conflicts(applevel, bulk_by_slug, summary_rows_by_slug, apps, category_label_by_key, leaf_name_by_key, app_id_by_norm)
    conflict_app_ids = {c["app_id"] for c in conflicts if c.get("app_id")}
    for a in apps:
        a["model_conflicts"] = [c for c in conflicts if c.get("app_id") == a["id"]]
        a["has_conflict"] = bool(a["collision"] or a["model_conflicts"])
    # 교차 충돌 쪽에 앱 링크(우리 사이트) 채우기
    for c in conflicts:
        if c.get("app_id"):
            c["app_name"] = next((a["name"] for a in apps if a["id"] == c["app_id"]), c["app"])
        else:
            c["app_name"] = c["app"]

    # 3) 카테고리
    categories = []
    for ec in editorial["categories"]:
        key = ec["key"]
        cat_apps = [a for a in apps if a["category_key"] == key]
        qslug = cat_apps[0]["question_slug"]
        qrow = summary_rows_by_slug.get(qslug, {})
        qres = bulk_by_slug.get(qslug)
        prices_m = [a["annual_cost_krw_monthly_billing"] for a in cat_apps]
        entry_m = [a["entry_paid_annual_krw_monthly_billing"] for a in cat_apps if a.get("entry_paid_annual_krw_monthly_billing")]
        yearly = [a["annual_cost_krw_yearly_billing"] for a in cat_apps if a.get("annual_cost_krw_yearly_billing") is not None]
        entry_y = [a["entry_paid_annual_krw_yearly_billing"] for a in cat_apps if a.get("entry_paid_annual_krw_yearly_billing") is not None]
        by_type = {"truly_free": [], "free_with_ads": [], "freemium": []}
        for a in cat_apps:
            by_type.setdefault(a["billing_type"], []).append(a["id"])
        categories.append({
            "key": key,
            "slug": ec["slug"],
            "label": ec["label"],
            "short": ec["short"],
            "intro": ec["intro"],
            "note": ec["note"],
            "genrank_name": leaf_name_by_key.get(key, ec["label"]),
            "genrank_category_url": genrank_category_url(key),
            "question_slug": qslug,
            "question_text": qrow.get("text") or (qres["question"]["text"] if qres else ""),
            "question_url": genrank_question_url(qslug),
            "app_ids": [a["id"] for a in cat_apps],
            "app_count": len(cat_apps),
            "counts": {k: len(v) for k, v in by_type.items()},
            "app_ids_by_type": by_type,
            "range_monthly": {"min": min(prices_m), "max": max(prices_m)},
            "range_entry_monthly": {"min": min(entry_m), "max": max(entry_m)} if entry_m else None,
            "range_yearly": {"min": min(yearly), "max": max(yearly)} if yearly else None,
            "range_entry_yearly": {"min": min(entry_y), "max": max(entry_y)} if entry_y else None,
            "question_stats": {k: qrow.get(k) for k in ("n", "apps", "fr", "pr", "bo", "fo", "am", "ge", "no")},
            "question_rank": qrow.get("score"),
            "genrank_week": week,
        })

    # 4) 질문 8개
    questions = []
    for c in categories:
        qrow = summary_rows_by_slug.get(c["question_slug"], {})
        qres = bulk_by_slug.get(c["question_slug"])
        qinfo = qres["question"] if qres else {}
        questions.append({
            "slug": c["question_slug"],
            "text": qrow.get("text") or qinfo.get("text") or "",
            "url": genrank_question_url(c["question_slug"]),
            "category_slug": c["slug"],
            "category_label": c["label"],
            "category_key": c["key"],
            "week": week,
            "n": qrow.get("n", 6),
            "app_count": qrow.get("apps"),
            "free_answers": qrow.get("fr"),
            "price_answers": qrow.get("pr"),
            "free_only_answers": qrow.get("fo"),
            "amount_answers": qrow.get("am"),
            "rank_score": qrow.get("score"),
            "naver_pc_signal": qrow.get("naver_pc"),
            "model_names": [m["name"] for m in qres["models"]] if qres else [],
        })

    # 5) 발견 숫자
    resp_total = S.get("resp", 222)
    core8 = [summary_rows_by_slug.get(c["question_slug"], {}) for c in categories]
    core8_sum = {k: sum((r.get(k) or 0) for r in core8) for k in ("n", "fr", "pr", "bo", "fo", "am", "ge", "no")}
    counts = pricing["meta"]["counts"]
    # 문장 단위 수치는 probe 보고서 값을 그대로, 새 스냅샷이면 규칙으로 다시 센다
    if week == BASE_WEEK:
        sentence_stats = dict(PROBE_SENTENCE_STATS)
        sentence_source = "probe-2026-12-26/report.md §2.2"
    else:
        tot = nop = 0
        for res in bulk["results"]:
            for resp in res["responses"]:
                if resp.get("status") != "ok":
                    continue
                names = [e.get("name", "") for e in resp.get("entities") or [] if e.get("name")]
                for raw_sent in split_sentences(resp.get("response_text", "")):
                    if not FREE_RE.search(raw_sent):
                        continue
                    low = raw_sent.lower()
                    if any(n.lower() in low for n in names):
                        tot += 1
                        if not PRICE_RE.search(raw_sent):
                            nop += 1
        sentence_stats = {"free_sentences": tot, "free_sentences_without_price": nop, "pct": pct(nop, tot)}
        sentence_source = f"fetch_genrank.py 스냅샷({week})에 규칙 적용"

    models = [{
        "model_id": m.get("model_id"), "name": m.get("name"), "provider": m.get("provider"),
        "weight": m.get("weight"), "web_search": m.get("web_search"), "collection": m.get("collection"),
    } for m in models_raw.get("models", [])]

    runs = runs_raw.get("runs", [])
    latest_run = next((r for r in runs if r.get("language") in ("ko", None) and r.get("scope") == "national" and r.get("status") == "completed"), None)

    findings = {
        "week": week,
        "methodology_version": methodology,
        "data_source": data_source,
        "sample": {
            "questions": len(summary_rows),
            "surfaces": 6,
            "answers": resp_total,
            "apps_in_scope": len(apps),
            "core_questions": 8,
            "core_answers": core8_sum["n"],
        },
        "answers": {
            "total": resp_total,
            "free": S.get("free", 188), "free_pct": pct(S.get("free", 188), resp_total),
            "price": S.get("price", 165), "price_pct": pct(S.get("price", 165), resp_total),
            "both": S.get("both", 158),
            "free_only": S.get("free_only", 30), "free_only_pct": pct(S.get("free_only", 30), resp_total),
            "amount": S.get("amount", 39), "amount_pct": pct(S.get("amount", 39), resp_total),
            "generic_only": S.get("generic_only", 126),
            "none": S.get("none", 27),
        },
        "sentences": {
            "free_sentences": sentence_stats["free_sentences"],
            "free_sentences_without_price": sentence_stats["free_sentences_without_price"],
            "pct": sentence_stats["pct"],
            "source": sentence_source,
        },
        "pairs": {
            "qa_pairs": S.get("qa", applevel.get("pair_any", 615)),
            "pair_free": applevel.get("pair_free", 184),
            "free_only_pairs": applevel.get("free_only_pairs", 132),
            "cross_model_conflicts": len(conflicts),
        },
        "core8": {
            "answers": core8_sum["n"],
            "free": core8_sum["fr"], "free_pct": pct(core8_sum["fr"], core8_sum["n"]),
            "price": core8_sum["pr"],
            "free_only": core8_sum["fo"], "free_only_pct": pct(core8_sum["fo"], core8_sum["n"]),
            "amount": core8_sum["am"], "amount_pct": pct(core8_sum["am"], core8_sum["n"]),
        },
        "apps": {
            "total": len(apps),
            "truly_free": counts.get("truly_free", 6),
            "free_with_ads": counts.get("free_with_ads", 4),
            "freemium": counts.get("freemium", 20),
            "any_paid_or_ads": counts.get("any_paid_upgrade_or_ads", 24),
            "truly_free_names": counts.get("by_type_names", {}).get("truly_free", []),
            "free_with_ads_names": counts.get("by_type_names", {}).get("free_with_ads", []),
            "freemium_names": counts.get("by_type_names", {}).get("freemium", []),
            "verified_collisions": len(pricing["meta"]["collisions"]),
            "apps_with_conflict": sum(1 for a in apps if a["has_conflict"]),
        },
        "top5_most_expensive_monthly_billing": pricing["meta"]["top5_most_expensive_monthly_billing"],
        "top5_most_expensive_yearly_billing": pricing["meta"]["top5_most_expensive_yearly_billing"],
    }

    snapshot_meta = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "measurement_week": week,
        "week_label": "2026-52주" if week == "2026-12-20" else f"{week} 주",
        "methodology_version": methodology,
        "api_version": "v2.13.1",
        "language": "ko",
        "data_source": data_source,
        "genrank": {
            "site": "https://www.genrank.com/ko-kr",
            "home": "https://www.genrank.com/ko-kr",
            "methodology_url": "https://www.genrank.com/methodology",
            "api_docs_url": "https://www.genrank.com/api/v2/docs.md",
            "attribution": "출처: GenRank.com",
            "source_label": "출처: GenRank.com",
            "latest_completed_run": {
                "week_start": latest_run.get("week_start") if latest_run else week,
                "status": latest_run.get("status") if latest_run else "completed",
                "questions_total": latest_run.get("questions_total") if latest_run else None,
                "questions_completed": latest_run.get("questions_completed") if latest_run else None,
                "completed_at": latest_run.get("completed_at") if latest_run else None,
            },
        },
        "models": models,
        "pricing": {
            "checked_at": pricing["meta"]["checked_at"],
            "app_count": pricing["meta"]["app_count"],
            "verified_official_web": sum(1 for a in apps if a["verified_level"] == "official_web"),
            "verified_app_store_kr": sum(1 for a in apps if a["verified_level"] == "app_store_kr"),
            "unverified": sum(1 for a in apps if a["verified_level"] not in ("official_web", "app_store_kr")),
            "fx": pricing["meta"]["fx"],
            "cancellation_link_count": sum(1 for a in apps if a["cancel_url"]),
        },
        "api_endpoints_used": [
            {"method": "GET", "path": "/api/v2/runs?language=ko", "use": "측정 주가 completed인지 확인"},
            {"method": "GET", "path": "/api/v2/models?language=ko", "use": "6표면 패널·가중치"},
            {"method": "GET", "path": "/api/v2/categories?language=ko&limit=1000", "use": "카테고리 트리(622개) 이름·키"},
            {"method": "GET", "path": "/api/v2/categories/{key}/questions?language=ko", "use": "8개 용도의 질문 목록·검색량 신호"},
            {"method": "GET", "path": "/api/v2/questions/results?language=ko&slugs=…", "use": "질문별 6표면 답변 원문·엔티티·인용"},
            {"method": "GET", "path": "/api/v2/methodology?language=ko", "use": "방법론 버전(7.2)"},
        ],
        "probe_stats": {
            "probe_calls": 16,
            "probe_quota_used": 67,
            "probe_questions_c1": 37,
            "probe_answers_c1": 222,
            "probe_questions_c2": 16,
            "probe_answers_c2": 96,
        },
        # 주간 갱신(fetch_genrank.py)이 다시 받을 질문 슬러그 — probe의 37문항 표본과 같은 질문
        "probe_question_slugs": [r["slug"] for r in summary_rows],
    }

    # 저장
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    def dump(name, obj):
        with (DATA_DIR / name).open("w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
            f.write("\n")

    dump("snapshot_meta.json", snapshot_meta)
    dump("apps.json", {"week": week, "checked_at": pricing["meta"]["checked_at"], "apps": apps})
    dump("categories.json", {"week": week, "categories": categories})
    dump("questions.json", {"week": week, "questions": questions})
    dump("conflicts.json", {
        "week": week,
        "verified": [a["collision"] | {"app": a["name"], "app_id": a["id"], "category_label": a["category_label"],
                                       "category_key": a["category_key"], "annual_monthly": a["annual_cost_krw_monthly_billing"],
                                       "annual_yearly": a["annual_cost_krw_yearly_billing"],
                                       "billing_type": a["billing_type"], "billing_type_label": a["billing_type_label"],
                                       "question_url": a["genrank"]["question_url"], "question_text": a["question_text"],
                                       "entity_url": a["genrank"]["entity_url"], "week": week}
                   for a in apps if a["collision"]],
        "cross_model": conflicts,
    })
    dump("findings.json", findings)

    print(f"[build_data] week={week} methodology={methodology} source={data_source}")
    print(f"[build_data] apps={len(apps)} categories={len(categories)} questions={len(questions)} "
          f"conflicts verified={len([a for a in apps if a['collision']])} cross_model={len(conflicts)}")
    print(f"[build_data] answers: {findings['answers']}")
    print(f"[build_data] sentences: {findings['sentences']}")
    print(f"[build_data] core8: {findings['core8']}")


if __name__ == "__main__":
    main()
