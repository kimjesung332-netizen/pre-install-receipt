#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_genrank.py — GenRank.com API v2에서 새 측정 주가 나왔을 때만 저장본을 갱신한다.

  · API 키는 오직 환경변수 GENRANK_API_KEY 에서만 읽는다.
    (코드·저장 파일·dist·로그 어디에도 키를 쓰지 않는다. --verbose 로도 키를 찍지 않는다.)
  · 먼저 GET /runs?language=ko 로 최신 완료 주를 확인한다. 지금 저장된 주와 같으면
    더 이상 호출하지 않고 끝낸다(쿼터 절약).
  · 새 주가 completed 이면 우리가 쓰는 질문 37개(probe 표본과 같은 질문)만 GET /questions/results 로 받아
    data/genrank_snapshot.json 에 정규화해 저장한다.
    → 그다음 `python3 scripts/build_data.py && python3 build.py` 로 사이트를 다시 만든다.

사용:
    GENRANK_API_KEY=... python3 scripts/fetch_genrank.py            # 확인 → 새 주면 갱신
    GENRANK_API_KEY=... python3 scripts/fetch_genrank.py --check-only
    GENRANK_API_KEY=... python3 scripts/fetch_genrank.py --force    # 같은 주를 다시 받기
    python3 scripts/fetch_genrank.py --dry-run                      # 키 없이 새 주인지만 확인(요청 안 함)

키 없이 오프라인으로 사이트를 다시 만들 때는 필요 없다. data/ 에 이미 저장된 스냅샷을 쓴다.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"
SNAPSHOT_PATH = DATA_DIR / "genrank_snapshot.json"
API_BASE = "https://www.genrank.com/api/v2"
LANGUAGE = "ko"
USER_AGENT = "gijeon-bill/1.0 (+static site weekly refresh; python-urllib)"


class ApiError(RuntimeError):
    def __init__(self, status, code, message, retry_after=None):
        super().__init__(f"HTTP {status} {code}: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after


def api_get(path, params, api_key, timeout=25, retries=2):
    query = urllib.parse.urlencode(params, safe=",")
    url = f"{API_BASE}{path}?{query}"
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    })
    attempt = 0
    while True:
        attempt += 1
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                body = json.loads(raw.decode("utf-8"))
                headers = {k: v for k, v in resp.headers.items() if k.lower().startswith("x-") or k.lower() == "retry-after"}
                return body, headers
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try:
                payload = json.loads(raw)
            except Exception:
                payload = {}
            code = payload.get("code", "")
            message = payload.get("error", raw[:200])
            retry_after = payload.get("retry_after_seconds") or payload.get("retry_after")
            if e.code in (429, 503) and attempt <= retries:
                wait = int(retry_after or e.headers.get("Retry-After") or 20)
                wait = max(1, min(wait, 70))
                print(f"  · {e.code} {code} — {wait}초 뒤 한 번 더 시도합니다", file=sys.stderr)
                time.sleep(wait)
                continue
            raise ApiError(e.code, code, message, retry_after) from None
        except urllib.error.URLError as e:
            if attempt <= retries:
                time.sleep(5)
                continue
            raise ApiError(0, "NETWORK", str(e.reason)) from None


def load_questions():
    """probe의 37문항 전체(있으면) 또는 핵심 8문항 슬러그."""
    meta_path = DATA_DIR / "snapshot_meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        pool = meta.get("probe_question_slugs") or []
        if pool:
            return pool
    q = json.loads((DATA_DIR / "questions.json").read_text(encoding="utf-8"))
    return [x["slug"] for x in q["questions"]]


def latest_completed_week(runs_body):
    runs = runs_body.get("runs", [])
    ko_national = [r for r in runs if r.get("language") in ("ko", None) and r.get("scope") == "national"]
    done = [r for r in ko_national if r.get("status") == "completed"]
    if not done:
        return None, None
    done.sort(key=lambda r: r.get("week_start", ""), reverse=True)
    return done[0], ko_national


def current_week():
    meta_path = DATA_DIR / "snapshot_meta.json"
    if meta_path.exists():
        return json.loads(meta_path.read_text(encoding="utf-8")).get("measurement_week")
    return None


def normalize_question_result(result, model_names):
    q = result.get("question", {})
    responses = []
    for resp in result.get("responses", []):
        responses.append({
            "model_id": resp.get("model_id"),
            "model_name": model_names.get(resp.get("model_id"), resp.get("model_id")),
            "measured_at": resp.get("measured_at"),
            "week_start": resp.get("week_start"),
            "route": resp.get("route"),
            "status": resp.get("status"),
            "response_text": resp.get("response_text", ""),
            "entities": [
                {"id": e.get("id"), "slug": e.get("slug"), "name": e.get("name"), "rank": e.get("rank"), "role": e.get("role")}
                for e in (resp.get("entities") or [])
            ],
            "citations": [
                {"url": c.get("url"), "domain": c.get("domain"), "title": c.get("title"), "type": c.get("type")}
                for c in (resp.get("citations") or [])
            ],
        })
    return {
        "question": {
            "id": q.get("id"), "slug": q.get("slug"), "text": q.get("text"), "status": q.get("status"),
            "intent": q.get("intent"), "topic": q.get("topic"), "categories": q.get("categories") or [],
        },
        "week_start": result.get("week_start"),
        "methodology_version": result.get("methodology_version"),
        "models": [
            {"model_id": m.get("model_id"), "name": m.get("name"), "provider": m.get("provider"),
             "weight": m.get("weight"), "web_search": m.get("web_search"), "collection": m.get("collection")}
            for m in result.get("models", [])
        ],
        "responses": responses,
        "cells_4w": result.get("cells_4w"),
        "entities": result.get("entities") or [],
    }


def main():
    ap = argparse.ArgumentParser(description="GenRank API v2 주간 스냅샷 갱신 (키는 GENRANK_API_KEY 환경변수만)")
    ap.add_argument("--check-only", action="store_true", help="새 측정 주가 있는지만 확인")
    ap.add_argument("--force", action="store_true", help="같은 주라도 다시 받는다")
    ap.add_argument("--week", help="특정 주(YYYY-MM-DD, 일요일 시작)를 지정해 받는다")
    ap.add_argument("--out", default=str(SNAPSHOT_PATH), help="저장 경로 (기본 data/genrank_snapshot.json)")
    ap.add_argument("--dry-run", action="store_true", help="키 없이 무엇을 할지만 출력")
    args = ap.parse_args()

    saved_week = current_week()
    print(f"[fetch_genrank] 지금 저장된 측정 주: {saved_week or '없음'}")

    if args.dry_run:
        print("[fetch_genrank] --dry-run: 네트워크 요청 없음. 실제 갱신은 GENRANK_API_KEY 를 환경변수로 넣고 실행하세요.")
        print("  예) GENRANK_API_KEY=... python3 scripts/fetch_genrank.py")
        return 0

    api_key = os.environ.get("GENRANK_API_KEY", "").strip()
    if not api_key:
        print("[fetch_genrank] 환경변수 GENRANK_API_KEY 가 없습니다. 키는 환경변수로만 넘기세요.", file=sys.stderr)
        print("  예) read -rs GENRANK_API_KEY && export GENRANK_API_KEY", file=sys.stderr)
        return 2

    calls = []

    try:
        # 1) 에디션 상태 확인 (문항 수와 무관하게 1점)
        runs_body, runs_headers = api_get("/runs", {"language": LANGUAGE, "weeks": 4}, api_key)
        calls.append({"path": "/runs", "status": 200})
        latest, all_runs = latest_completed_week(runs_body)
        if not latest:
            print("[fetch_genrank] 완료된 한국어 주간 실행이 아직 없습니다.", file=sys.stderr)
            return 1
        latest_week = latest["week_start"]
        print(f"[fetch_genrank] GenRank 최신 완료 주: {latest_week} "
              f"({latest.get('questions_completed')}/{latest.get('questions_total')}문항, 완료 {latest.get('completed_at')})")

        target_week = args.week or latest_week
        must_fetch = args.force or args.week is not None or not saved_week or target_week > saved_week

        if args.check_only:
            if target_week > (saved_week or ""):
                print(f"[fetch_genrank] 새 측정 주가 있습니다: {saved_week} → {target_week}. --check-only 로 끝냅니다.")
            else:
                print(f"[fetch_genrank] 새 측정 주가 없습니다 (저장본 {saved_week}). 호출을 여기서 멈춥니다.")
            return 0

        if not must_fetch:
            print(f"[fetch_genrank] 이미 최신 주({saved_week})가 저장되어 있습니다. 갱신할 것이 없어 호출을 멈춥니다. "
                  f"(같은 주를 다시 받으려면 --force)")
            return 0

        if latest_week != target_week:
            # 지정 주가 최신 완료 주가 아니면 /runs 에서 completed 인지 확인한 주만 받는다
            ok = any(r.get("week_start") == target_week and r.get("status") == "completed" for r in all_runs)
            if not ok:
                print(f"[fetch_genrank] {target_week} 주는 아직 completed 가 아닙니다. 새 주가 끝난 뒤 다시 실행하세요.", file=sys.stderr)
                return 1

        # 2) 패널·방법론 (각 1점)
        models_body, _ = api_get("/models", {"language": LANGUAGE}, api_key)
        calls.append({"path": "/models", "status": 200})
        methodology_body, _ = api_get("/methodology", {"language": LANGUAGE}, api_key)
        calls.append({"path": "/methodology", "status": 200})
        panel = [
            {"model_id": m.get("model_id"), "name": m.get("name"), "provider": m.get("provider"),
             "weight": m.get("weight"), "effective_from": m.get("effective_from"),
             "web_search": m.get("web_search"), "collection": m.get("collection")}
            for m in models_body.get("models", [])
        ]
        model_names = {m["model_id"]: m["name"] for m in panel}

        # 3) 질문 일괄 결과 (돌려준 문항 수만큼 차감: 37문항=37점)
        slugs = load_questions()
        params = {"language": LANGUAGE, "slugs": ",".join(slugs)}
        if args.week:
            params["week"] = args.week
        bulk_body, bulk_headers = api_get("/questions/results", params, api_key)
        calls.append({"path": "/questions/results", "status": 200, "questions": len(slugs)})

        results = bulk_body.get("results", [])
        questions = [normalize_question_result(r, model_names) for r in results]
        missing = bulk_body.get("missing", [])
        if missing:
            print(f"[fetch_genrank] 응답에 없는 질문: {missing}", file=sys.stderr)
        week_starts = sorted({q.get("week_start") for q in questions if q.get("week_start")})
        methodology_version = next((q.get("methodology_version") for q in questions if q.get("methodology_version")), None)

        snapshot = {
            "meta": {
                "saved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "week_start": week_starts[-1] if week_starts else target_week,
                "language": LANGUAGE,
                "scope": "national",
                "methodology_version": methodology_version,
                "api_version": "v2",
                "api_base": API_BASE,
                "attribution": "출처: GenRank.com",
                "run_status": "completed",
                "run": {
                    "week_start": latest.get("week_start"),
                    "status": latest.get("status"),
                    "questions_total": latest.get("questions_total"),
                    "questions_completed": latest.get("questions_completed"),
                    "completed_at": latest.get("completed_at"),
                },
                "question_slugs": slugs,
                "question_count": len(questions),
                "answer_count": sum(len(q["responses"]) for q in questions),
                "missing": missing,
                "calls": calls,
                "quota_headers": {
                    "daily_limit": bulk_headers.get("X-Quota-Limit"),
                    "daily_remaining": bulk_headers.get("X-Quota-Remaining"),
                    "monthly_limit": bulk_headers.get("X-Quota-Month-Limit"),
                    "monthly_remaining": bulk_headers.get("X-Quota-Month-Remaining"),
                },
                "note": "이 파일은 fetch_genrank.py가 GenRank.com API v2에서 받아 정규화한 저장본입니다. 키는 들어 있지 않습니다.",
            },
            "methodology": {
                "current": methodology_body.get("current"),
                "next": methodology_body.get("next"),
                "url": methodology_body.get("url"),
            },
            "models": panel,
            "questions": questions,
        }

        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = out_path.with_suffix(out_path.suffix + ".tmp")
        tmp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp.replace(out_path)

        qh = snapshot["meta"]["quota_headers"]
        print(f"[fetch_genrank] 저장 완료: {out_path}")
        print(f"[fetch_genrank] 주: {snapshot['meta']['week_start']} · 방법론 v{methodology_version} · "
              f"질문 {len(questions)}개 · 답변 {snapshot['meta']['answer_count']}개")
        if qh.get("daily_remaining") is not None:
            print(f"[fetch_genrank] 오늘 남은 쿼터: {qh.get('daily_remaining')}/{qh.get('daily_limit')} · "
                  f"이번 달: {qh.get('monthly_remaining')}/{qh.get('monthly_limit')}")
        print("[fetch_genrank] 다음: python3 scripts/build_data.py && python3 build.py")
        return 0

    except ApiError as e:
        print(f"[fetch_genrank] API 오류 — {e} (api_key는 출력하지 않습니다)", file=sys.stderr)
        if e.status == 429:
            print("  · 한도 초과입니다. Retry-After 시간이 지난 뒤 다시 실행하세요.", file=sys.stderr)
        elif e.status == 401:
            print("  · 키가 없거나 멈춘 키입니다. 환경변수 GENRANK_API_KEY 값을 확인하세요.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
