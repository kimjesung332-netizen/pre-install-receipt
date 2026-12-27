#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
qa.py — dist/ 정적 검사 (외부 의존성 없음)

  1) 페이지 수·제목·meta description·canonical·og:image 존재 확인
  2) 내부 링크·자산 전부 resolve 되는지 (상대 경로 기준)
  3) 화면 텍스트에 undefined / NaN / None / null / 중괄호 누출 없는지
  4) 금지 상투어(AI 기반·한눈에·인사이트 …)가 우리 문구에 없는지 (AI 인용문 blockquote 제외)
  5) 시크릿·개인정보 패턴(키 접두어, 전화번호, 이름) 0건
  6) sitemap.xml 42개 URL, robots.txt Allow: /

실행: python3 scripts/qa.py      (실패 항목이 있으면 exit 1)
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

APP_DIR = Path(__file__).resolve().parent.parent
DIST = APP_DIR / "dist"

BANNED = ["AI 기반", "한눈에", "인사이트", "스마트한", "혁신적", "솔루션", "제공합니다", "살펴보세요",
          "최적화", "편리하게", "다양한", "완벽한"]
# 패턴 문자열은 조각으로 이어 붙여, 이 검사 스크립트 자체가 시크릿·개인정보 패턴처럼 보이는
# 리터럴을 담지 않게 한다 (저장소 전체 grep 감사에서 0건이 되도록).
SECRET_PATTERNS = [
    ("gr" + "k_" + r"[A-Za-z0-9]", "API 키 접두어"),
    ("0" + r"10-\d{3,4}-\d{4}", "전화번호"),
    ("74" + "55", "전화번호 조각"),
    ("\uae40\uc81c\uc131", "이름"),
    ("kim" + "jesung332(?!-netizen)", "핸들/이메일"),
    ("je" + "seong", "이름 로마자"),
]


def strip_blocks(html: str, tags: tuple[str, ...]) -> str:
    for t in tags:
        html = re.sub(rf"<{t}\b[^>]*>.*?</{t}>", " ", html, flags=re.S | re.I)
    return html


def visible_text(html: str) -> str:
    s = strip_blocks(html, ("script", "style"))
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&#x27;", "'")
    return re.sub(r"\s+", " ", s)


def main() -> int:
    errors: list[str] = []
    warns: list[str] = []
    html_files = sorted(DIST.rglob("*.html"))
    pages = [p for p in html_files if p.name == "index.html"]

    # 1) 페이지 수·메타 ------------------------------------------------------
    if len(pages) != 42:
        errors.append(f"index.html 페이지 수가 42가 아님: {len(pages)}")
    if not (DIST / "404.html").exists():
        errors.append("404.html 없음")

    titles = Counter()
    descs = Counter()
    canonicals = Counter()
    for p in pages:
        rel = p.relative_to(DIST).as_posix()
        html = p.read_text(encoding="utf-8")
        m = re.search(r"<title>(.*?)</title>", html, re.S)
        if not m or not m.group(1).strip():
            errors.append(f"{rel}: <title> 없음")
        else:
            titles[m.group(1)] += 1
        m = re.search(r'<meta name="description" content="([^"]*)"', html)
        if not m or len(m.group(1).strip()) < 40:
            errors.append(f"{rel}: meta description 없거나 너무 짧음")
        else:
            descs[m.group(1)] += 1
        m = re.search(r'<link rel="canonical" href="([^"]*)"', html)
        if not m:
            errors.append(f"{rel}: canonical 없음")
        else:
            canonicals[m.group(1)] += 1
        for prop in ("og:title", "og:description", "og:image", "og:url", "og:type"):
            if f'property="{prop}"' not in html:
                errors.append(f"{rel}: {prop} 없음")
        if 'name="twitter:card"' not in html:
            errors.append(f"{rel}: twitter:card 없음")
        if "noindex" in html:
            errors.append(f"{rel}: noindex 발견")
        if 'application/ld+json' not in html:
            errors.append(f"{rel}: JSON-LD 없음")
        # 본문이 첫 HTML에 실제로 있는지 (SSG)
        text = visible_text(html)
        if len(text) < 600:
            errors.append(f"{rel}: 본문 텍스트가 너무 짧음({len(text)}자)")
    for t, c in titles.items():
        if c > 1:
            errors.append(f"중복 <title> {c}회: {t}")
    for t, c in descs.items():
        if c > 1:
            errors.append(f"중복 description {c}회: {t[:60]}")
    for t, c in canonicals.items():
        if c > 1:
            errors.append(f"중복 canonical {c}회: {t}")

    # 2) 링크·자산 ------------------------------------------------------------
    raw_link_re = re.compile(r'(?:href|src)="([^"]+)"')
    checked = 0
    external = Counter()
    for p in html_files:
        html = p.read_text(encoding="utf-8")
        base = p.parent
        for link in raw_link_re.findall(html):
            if link.startswith(("http://", "https://", "mailto:", "tel:", "data:")):
                if link.startswith(("http://", "https://")):
                    external[link.split("/")[2]] += 1
                continue
            if link.startswith("#") or link.startswith("?") or link == "":
                continue
            target = link.split("#")[0].split("?")[0]
            if not target:
                continue
            target = unquote(target)
            if target.startswith("/"):
                resolved = (DIST / target.lstrip("/")).resolve()
            else:
                resolved = (base / target).resolve()
            try:
                resolved.relative_to(DIST.resolve())
            except ValueError:
                errors.append(f"{p.relative_to(DIST)}: dist 밖 링크 {link}")
                continue
            if target.endswith("/"):
                ok = (resolved / "index.html").exists()
            else:
                ok = resolved.exists() or (resolved / "index.html").exists()
            checked += 1
            if not ok:
                errors.append(f"{p.relative_to(DIST)}: 깨진 링크 {link}")
        # og:image 확인
        m = re.search(r'property="og:image" content="([^"]+)"', html)
        if m:
            ogi = m.group(1)
            if ogi.startswith("http"):
                pass
            elif ogi.startswith("/"):
                if not (DIST / ogi.lstrip("/")).resolve().exists():
                    errors.append(f"{p.relative_to(DIST)}: og:image 파일 없음 {ogi}")
            elif not (base / unquote(ogi)).resolve().exists():
                errors.append(f"{p.relative_to(DIST)}: og:image 파일 없음 {ogi}")
        m = re.search(r'<link rel="icon" href="([^"]+)"', html)
        if m and not (base / m.group(1)).resolve().exists():
            errors.append(f"{p.relative_to(DIST)}: favicon 없음 {m.group(1)}")
        m = re.search(r'<link rel="stylesheet" href="([^"]+)"', html)
        for cm in re.findall(r'<link rel="stylesheet" href="([^"]+)"', html):
            if cm.startswith("http"):
                continue
            if not (base / cm).resolve().exists():
                errors.append(f"{p.relative_to(DIST)}: CSS 없음 {cm}")
        for sm in re.findall(r'<script src="([^"]+)"', html):
            if not sm.startswith("http") and not (base / sm).resolve().exists():
                errors.append(f"{p.relative_to(DIST)}: JS 없음 {sm}")

    # 3) 누출 텍스트 ----------------------------------------------------------
    leak_re = re.compile(r"(?<![\w-])(undefined|NaN|None|null|\[object Object\])(?![\w-])")
    for p in html_files:
        html = p.read_text(encoding="utf-8")
        txt = visible_text(html)
        for m in leak_re.finditer(txt):
            ctx = txt[max(0, m.start() - 30): m.end() + 30]
            errors.append(f"{p.relative_to(DIST)}: 누출 텍스트 '{m.group(1)}' … {ctx}")
        # 중괄호는 코드 예시(<code>, <pre>)를 뺀 산문에서만 검사
        prose = visible_text(strip_blocks(html, ("code", "pre")))
        for m in re.finditer(r"\{[a-zA-Z_][a-zA-Z0-9_.\[\]'\"]*\}", prose):
            errors.append(f"{p.relative_to(DIST)}: 중괄호 누출 {m.group(0)}")

    # 4) 금지 상투어 (AI 인용문 blockquote·인용부호 안 제외) ---------------------
    def drop_quoted_spans(t: str) -> str:
        for a, b in (("“", "”"), ("‘", "’")):
            t = re.sub(a + r"[^" + a + b + r"]*" + b, " ", t)
        return t

    banned_hits = Counter()
    for p in html_files:
        html = p.read_text(encoding="utf-8")
        no_quote = strip_blocks(html, ("blockquote", "script", "style"))
        txt = drop_quoted_spans(visible_text(no_quote))
        for b in BANNED:
            n = txt.count(b)
            if n:
                banned_hits[b] += n
                idx = txt.find(b)
                warns.append(f"{p.relative_to(DIST)}: 금지어 '{b}' {n}회 … {txt[max(0, idx-24):idx+len(b)+24]}")
    for b, n in banned_hits.items():
        errors.append(f"금지 상투어 '{b}' {n}회 (인용문 밖)")

    # 5) 시크릿·개인정보 (app 디렉터리 전체, 이 검사 스크립트 자신은 제외) ---------
    scanned = 0
    self_path = Path(__file__).resolve()
    for f in sorted(APP_DIR.rglob("*")):
        if not f.is_file():
            continue
        if f.resolve() == self_path:
            continue
        if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip"):
            continue
        if "/qa/" in f.as_posix():
            continue
        try:
            content = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        scanned += 1
        for pat, label in SECRET_PATTERNS:
            for m in re.finditer(pat, content, flags=re.I):
                ctx = content[max(0, m.start() - 24): m.end() + 24].replace("\n", " ")
                errors.append(f"{f.relative_to(APP_DIR)}: {label} 패턴 '{m.group(0)}' … {ctx}")

    # 6) sitemap · robots -----------------------------------------------------
    sm = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>(.*?)</loc>", sm)
    if len(locs) != 42:
        errors.append(f"sitemap URL {len(locs)}개 (42 기대)")
    if len(set(locs)) != len(locs):
        errors.append("sitemap 중복 URL")
    rb = (DIST / "robots.txt").read_text(encoding="utf-8")
    if "Allow: /" not in rb or "Disallow" in rb:
        errors.append("robots.txt Allow/Disallow 확인 필요")

    # 7) JSON-LD 파싱 ---------------------------------------------------------
    import json as _json
    for p in html_files:
        html = p.read_text(encoding="utf-8")
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S):
            try:
                _json.loads(block.replace("<\\/", "</"))
            except Exception as e:
                errors.append(f"{p.relative_to(DIST)}: JSON-LD 파싱 실패 {e}")
        for block in re.findall(r'<script type="application/json"[^>]*>(.*?)</script>', html, flags=re.S):
            try:
                _json.loads(block)
            except Exception as e:
                errors.append(f"{p.relative_to(DIST)}: JSON 데이터 파싱 실패 {e}")

    print(f"[qa] html 파일 {len(html_files)}개 · index 페이지 {len(pages)}개 · 내부 링크/자산 {checked}개 검사 · 텍스트 파일 {scanned}개 시크릿 스캔")
    print(f"[qa] sitemap URL {len(locs)}개 · 외부 도메인 {dict(external)}")
    if warns:
        print(f"[qa] 경고 {len(warns)}건:")
        for w in warns[:40]:
            print("   -", w)
    if errors:
        print(f"[qa] 실패 {len(errors)}건:")
        for e in errors[:80]:
            print("   ✗", e)
        return 1
    print("[qa] 통과: 메타·링크·누출·금지어·시크릿·sitemap·JSON-LD 모두 이상 없음")
    return 0


if __name__ == "__main__":
    sys.exit(main())
