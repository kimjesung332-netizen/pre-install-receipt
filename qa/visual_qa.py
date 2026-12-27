#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
visual_qa.py — 실제 Chromium(Playwright)으로 dist/를 열어 화면·동작·인쇄를 검사한다.

  사전: python3 -m http.server 8765 --bind 127.0.0.1  (app/ 디렉터리에서, dist/를 서빙)
  실행: PLAYWRIGHT_BROWSERS_PATH=/workspace/.cache/ms-playwright python3 qa/visual_qa.py

  결과: app/qa/*.png · qa/print-*.pdf · qa/*.ics · qa/report.json
"""
import json
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

QA_DIR = Path(__file__).resolve().parent
APP_DIR = QA_DIR.parent
BASE = "http://127.0.0.1:8765/dist"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_server():
    handler = partial(QuietHandler, directory=str(APP_DIR))
    srv = ThreadingHTTPServer(("127.0.0.1", 8765), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv

report = {"console_errors": [], "page_errors": [], "checks": {}, "overflow": {}, "tap": {}, "downloads": {}}


def attach_logs(page, tag):
    page.on("console", lambda m: report["console_errors"].append({"page": tag, "type": m.type, "text": m.text}) if m.type == "error" else None)
    page.on("pageerror", lambda e: report["page_errors"].append({"page": tag, "error": str(e)}))


def overflow_audit(page, tag):
    res = page.evaluate("""() => {
      const vw = window.innerWidth;
      const docW = document.documentElement.scrollWidth;
      const bad = [];
      const els = document.querySelectorAll('body *');
      for (const el of els) {
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') continue;
        const r = el.getBoundingClientRect();
        if (r.width === 0 && r.height === 0) continue;
        if (r.right > vw + 1 || r.left < -1) {
          // 스크롤 가능한 컨테이너 안의 내용은 제외
          let p = el.parentElement, inScroller = false;
          while (p && p !== document.body) {
            const pcs = getComputedStyle(p);
            if (/(auto|scroll)/.test(pcs.overflowX)) { inScroller = true; break; }
            p = p.parentElement;
          }
          if (!inScroller) bad.push({tag: el.tagName, cls: (el.className || '').toString().slice(0,60), left: Math.round(r.left), right: Math.round(r.right)});
        }
      }
      return {vw, docW, overflow: docW - vw, bad: bad.slice(0, 12)};
    }""")
    report["overflow"][tag] = res
    return res


def tap_audit(page, tag):
    res = page.evaluate("""() => {
      const small = [];
      const sel = 'a, button, input, select, [role="button"]';
      for (const el of document.querySelectorAll(sel)) {
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') continue;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) continue;
        // 본문 안의 글자 링크(inline)는 제외: 버튼·칩·입력·버튼형 링크만
        const isInlineLink = el.tagName === 'A' && cs.display === 'inline' && !el.className.match(/btn|chip|alt|cat-row|li-name/);
        if (isInlineLink) continue;
        if (r.height < 44 || r.width < 24) {
          small.push({tag: el.tagName, cls: (el.className||'').toString().slice(0,40), text: (el.textContent||'').trim().slice(0,20), w: Math.round(r.width), h: Math.round(r.height)});
        }
      }
      return small.slice(0, 25);
    }""")
    report["tap"][tag] = res
    return res


def main():
    srv = start_server()
    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ---------------- desktop ----------------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR", timezone_id="Asia/Seoul", accept_downloads=True)
        page = ctx.new_page()
        attach_logs(page, "desktop")
        page.goto(BASE + "/", wait_until="networkidle")
        page.screenshot(path=str(QA_DIR / "home-desktop.png"))
        page.screenshot(path=str(QA_DIR / "home-desktop-full.png"), full_page=True)
        report["checks"]["home_overflow_desktop"] = overflow_audit(page, "home-desktop")
        report["checks"]["home_rows_desktop"] = page.locator("#ledger-list .line-item").count()

        # 검색·필터·정렬·빈 결과
        page.fill("#ledger-search", "가계부")
        page.wait_for_timeout(120)
        vis_search = page.evaluate("() => [...document.querySelectorAll('#ledger-list .line-item')].filter(e => !e.hidden).map(e => e.dataset.name)")
        report["checks"]["search_가계부"] = vis_search
        page.fill("#ledger-search", "")
        page.click('#ledger-chips [data-filter="truly_free"]')
        page.wait_for_timeout(120)
        vis_free = page.evaluate("() => [...document.querySelectorAll('#ledger-list .line-item')].filter(e => !e.hidden).map(e => e.dataset.name)")
        report["checks"]["filter_truly_free"] = vis_free
        page.click('#ledger-chips [data-filter="conflict"]')
        page.wait_for_timeout(120)
        report["checks"]["filter_conflict_count"] = page.evaluate("() => [...document.querySelectorAll('#ledger-list .line-item')].filter(e => !e.hidden).length")
        page.fill("#ledger-search", "zzzz없는앱")
        page.wait_for_timeout(120)
        report["checks"]["empty_visible"] = page.locator("#ledger-empty").is_visible()
        page.screenshot(path=str(QA_DIR / "home-empty-desktop.png"))
        page.click("#ledger-empty [data-ledger-reset]")
        page.wait_for_timeout(120)
        report["checks"]["after_reset_rows"] = page.evaluate("() => [...document.querySelectorAll('#ledger-list .line-item')].filter(e => !e.hidden).length")

        # 앱 상세 (데스크톱) — Insight Timer
        page.goto(BASE + "/app/insight-timer/", wait_until="networkidle")
        page.screenshot(path=str(QA_DIR / "app-desktop.png"))
        page.screenshot(path=str(QA_DIR / "app-desktop-full.png"), full_page=True)
        overflow_audit(page, "app-desktop")
        report["checks"]["calc_default"] = page.evaluate("() => ({bill: document.querySelector('#calc-bill-date').textContent, remind: document.querySelector('#calc-remind-date').textContent, amount: document.querySelector('#calc-amount').textContent, note: document.querySelector('#calc-note').textContent})")
        # 체험 시작일 2027-01-05, 7일 → 첫 청구 01-12, 알림 01-09
        page.fill("#calc-start", "2027-01-05")
        page.wait_for_timeout(80)
        report["checks"]["calc_after_date"] = page.evaluate("() => ({bill: document.querySelector('#calc-bill-date').textContent, remind: document.querySelector('#calc-remind-date').textContent, amount: document.querySelector('#calc-amount').textContent})")
        page.click('#calc [data-billing="yearly"]')
        page.wait_for_timeout(80)
        report["checks"]["calc_yearly_amount"] = page.locator("#calc-amount").text_content()
        with page.expect_download() as dl:
            page.click("#calc-ics")
        d = dl.value
        ics_path = QA_DIR / "app-insight-timer.ics"
        d.save_as(str(ics_path))
        report["downloads"]["app_ics"] = d.suggested_filename

        # 담기 → 바구니 바
        page.click("#calc-add")
        page.wait_for_timeout(100)
        report["checks"]["cartbar_after_add"] = page.locator("#cartbar-text").text_content()
        report["checks"]["cartbar_visible"] = page.locator("#cartbar").evaluate("el => el.classList.contains('is-on')")

        # 앱 페이지: ChatGPT (연간 없음) + 완전 무료 페이지 (뱅크샐러드)
        page.goto(BASE + "/app/chatgpt/", wait_until="networkidle")
        report["checks"]["chatgpt_yearly_disabled"] = page.locator('#calc [data-billing="yearly"]').is_disabled()
        page.goto(BASE + "/app/banksalad/", wait_until="networkidle")
        page.screenshot(path=str(QA_DIR / "app-free-desktop.png"), full_page=True)
        report["checks"]["banksalad_calc_none"] = page.locator("#calc .calc-none").count()

        # 카테고리
        page.goto(BASE + "/category/budgeting/", wait_until="networkidle")
        page.screenshot(path=str(QA_DIR / "category-desktop.png"), full_page=True)
        overflow_audit(page, "category-desktop")

        # 대조관
        page.goto(BASE + "/conflicts/", wait_until="networkidle")
        page.screenshot(path=str(QA_DIR / "conflicts-desktop.png"))
        page.screenshot(path=str(QA_DIR / "conflicts-desktop-full.png"), full_page=True)
        overflow_audit(page, "conflicts-desktop")
        page.click('#cc-dir [data-dir="reverse"]')
        page.wait_for_timeout(120)
        report["checks"]["conflict_reverse_visible"] = page.evaluate("() => [...document.querySelectorAll('.collcard')].filter(e => !e.hidden).map(e => e.querySelector('h3').textContent.trim())")
        page.click('#cc-dir [data-dir="all"]')
        page.fill("#cc-search", "없는검색어zzz")
        page.wait_for_timeout(120)
        report["checks"]["conflict_empty_visible"] = page.locator("#cc-empty").is_visible()
        page.click("#cc-empty [data-cc-reset]")
        page.wait_for_timeout(120)
        report["checks"]["conflict_after_reset"] = page.evaluate("() => [...document.querySelectorAll('.collcard')].filter(e => !e.hidden).length")
        page.select_option("#pair-cat", label="명상")
        page.wait_for_timeout(100)
        report["checks"]["pairs_명상"] = page.evaluate("() => [...document.querySelectorAll('.pair')].filter(e => !e.hidden).map(e => e.querySelector('.pair-app').textContent.trim().split(' ')[0])")

        # 검증 기준
        page.goto(BASE + "/methodology/", wait_until="networkidle")
        page.screenshot(path=str(QA_DIR / "methodology-desktop.png"), full_page=True)
        overflow_audit(page, "methodology-desktop")

        # 내 청구서 (데스크톱): localStorage에 담긴 insight-timer 위에 추가
        page.goto(BASE + "/receipt/", wait_until="networkidle")
        page.screenshot(path=str(QA_DIR / "receipt-initial-desktop.png"), full_page=True)
        # 이미 insight-timer가 담겨 있음 (같은 컨텍스트 localStorage)
        report["checks"]["receipt_initial_items"] = page.locator("#picked-list .picked").count()
        page.click('#picker [data-cart-toggle="pyeonhan-gagyebu"]')
        page.click('#picker [data-cart-toggle="banksalad"]')
        page.click('#picker [data-cart-toggle="chatgpt"]')
        page.wait_for_timeout(150)
        page.screenshot(path=str(QA_DIR / "receipt-desktop.png"), full_page=True)
        overflow_audit(page, "receipt-desktop")
        report["checks"]["receipt_total_1"] = page.locator("#receipt-paper .r-row--lg b").text_content()
        # ChatGPT를 연간으로 토글 (연간 상품 없음 → disabled), 편한가계부 연간으로
        page.click('#picked-list .picked[data-id="pyeonhan-gagyebu"] [data-rc-billing="yearly"]')
        page.wait_for_timeout(120)
        report["checks"]["receipt_total_2"] = page.locator("#receipt-paper .r-row--lg b").text_content()
        report["checks"]["receipt_saving"] = page.locator("#receipt-paper .r-row--ok b").text_content()
        report["checks"]["receipt_paper_text"] = page.locator("#receipt-paper").inner_text()
        page.screenshot(path=str(QA_DIR / "receipt-desktop-2.png"), full_page=True)

        # 통합 .ics 다운로드
        with page.expect_download() as dl:
            page.click("#rc-ics")
        d = dl.value
        d.save_as(str(QA_DIR / "receipt-combined.ics"))
        report["downloads"]["receipt_ics"] = d.suggested_filename
        report["checks"]["receipt_msg"] = page.locator("#rcpt-msg").text_content()

        # 복사
        ctx.grant_permissions(["clipboard-read", "clipboard-write"])
        page.click("#rc-copy")
        page.wait_for_timeout(200)
        report["checks"]["receipt_msg_copy"] = page.locator("#rcpt-msg").text_content()

        # 인쇄 PDF (홈 / 내 청구서)
        page.goto(BASE + "/", wait_until="networkidle")
        page.emulate_media(media="print")
        page.pdf(path=str(QA_DIR / "print-home.pdf"), format="A4", print_background=True)
        page.emulate_media(media="screen")
        page.goto(BASE + "/receipt/", wait_until="networkidle")
        page.emulate_media(media="print")
        page.pdf(path=str(QA_DIR / "print-receipt.pdf"), format="A4", print_background=True)
        page.emulate_media(media="screen")

        # 데모 배너
        page.goto(BASE + "/?demo=error", wait_until="networkidle")
        report["checks"]["demo_error_banner"] = page.locator("#status-banner").is_visible()
        page.screenshot(path=str(QA_DIR / "home-demo-error-desktop.png"))
        page.goto(BASE + "/?demo=empty", wait_until="networkidle")
        report["checks"]["demo_empty_rows"] = page.evaluate("() => [...document.querySelectorAll('#ledger-list .line-item')].filter(e => !e.hidden).length")
        report["checks"]["demo_empty_state_visible"] = page.locator("#ledger-empty").is_visible()
        ctx.close()

        # ---------------- mobile 390×844 ----------------
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                                   locale="ko-KR", timezone_id="Asia/Seoul", accept_downloads=True,
                                   user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1")
        mp = mctx.new_page()
        attach_logs(mp, "mobile")
        mp.goto(BASE + "/", wait_until="networkidle")
        mp.screenshot(path=str(QA_DIR / "home-mobile.png"))
        mp.screenshot(path=str(QA_DIR / "home-mobile-full.png"), full_page=True)
        overflow_audit(mp, "home-mobile")
        tap_audit(mp, "home-mobile")

        mp.goto(BASE + "/app/insight-timer/", wait_until="networkidle")
        mp.screenshot(path=str(QA_DIR / "app-mobile.png"))
        mp.screenshot(path=str(QA_DIR / "app-mobile-full.png"), full_page=True)
        overflow_audit(mp, "app-mobile")
        tap_audit(mp, "app-mobile")

        mp.goto(BASE + "/conflicts/", wait_until="networkidle")
        mp.screenshot(path=str(QA_DIR / "conflicts-mobile.png"))
        mp.screenshot(path=str(QA_DIR / "conflicts-mobile-full.png"), full_page=True)
        overflow_audit(mp, "conflicts-mobile")

        mp.goto(BASE + "/category/meditation/", wait_until="networkidle")
        mp.screenshot(path=str(QA_DIR / "category-mobile-full.png"), full_page=True)
        overflow_audit(mp, "category-mobile")

        mp.goto(BASE + "/receipt/", wait_until="networkidle")
        mp.click('#picker [data-cart-toggle="insight-timer"]')
        mp.click('#picker [data-cart-toggle="calm"]')
        mp.wait_for_timeout(150)
        mp.screenshot(path=str(QA_DIR / "receipt-mobile.png"))
        mp.screenshot(path=str(QA_DIR / "receipt-mobile-full.png"), full_page=True)
        overflow_audit(mp, "receipt-mobile")
        tap_audit(mp, "receipt-mobile")
        report["checks"]["receipt_mobile_total"] = mp.locator("#receipt-paper .r-row--lg b").text_content()

        mp.goto(BASE + "/methodology/", wait_until="networkidle")
        overflow_audit(mp, "methodology-mobile")
        mp.screenshot(path=str(QA_DIR / "methodology-mobile-full.png"), full_page=True)

        # 360px 좁은 화면도 확인
        mctx.close()
        sctx = browser.new_context(viewport={"width": 360, "height": 780}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="ko-KR")
        sp = sctx.new_page()
        attach_logs(sp, "mobile360")
        for path, name in (("/", "home"), ("/app/insight-timer/", "app"), ("/receipt/", "receipt"), ("/conflicts/", "conflicts")):
            sp.goto(BASE + path, wait_until="networkidle")
            overflow_audit(sp, f"{name}-360")
        sctx.close()

        browser.close()

    srv.shutdown()

    (QA_DIR / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("== console errors:", len(report["console_errors"]), report["console_errors"][:5])
    print("== page errors:", len(report["page_errors"]), report["page_errors"][:5])
    for k, v in report["overflow"].items():
        print(f"== overflow {k}: vw={v['vw']} docW={v['docW']} over={v['overflow']} bad={len(v['bad'])}")
        for b in v["bad"][:6]:
            print("     ", b)
    for k, v in report["tap"].items():
        print(f"== tap<44 {k}: {len(v)}")
        for b in v[:10]:
            print("     ", b)
    print("== checks:")
    for k, v in report["checks"].items():
        s = str(v)
        print(f"   {k}: {s[:300]}")
    print("== downloads:", report["downloads"])


if __name__ == "__main__":
    sys.exit(main())
