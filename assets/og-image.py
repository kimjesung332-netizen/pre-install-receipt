#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
og-image.py — 1200×630 대표 이미지(영수증 에디토리얼) 생성기.
  pip install pillow  →  python3 assets/og-image.py  →  assets/og-image.png

수치는 data/findings.json · data/snapshot_meta.json 을 그대로 읽는다.
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"
OUT = APP_DIR / "assets" / "og-image.png"

SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
MONO = "/usr/share/fonts/pickle-hwp/NotoSansMonoCJKkr-Regular.ttf"

PAPER = (247, 245, 240)
SHEET = (255, 255, 255)
INK = (23, 22, 20)
MUTED = (92, 88, 82)
RULE = (217, 212, 203)
RULE_STRONG = (185, 178, 166)
RED = (184, 51, 42)
OCHRE = (143, 91, 0)
GREEN = (27, 107, 66)

W, H = 1200, 630


def load(name, size):
    return ImageFont.truetype(name, size)


def draw_bold(d, xy, text, font, fill, stroke=2):
    """Pillow의 Regular 한글 폰트를 굵게 보이게 한다.
    큰 글씨는 같은 색 stroke, 작은 한글(≤22px)은 오프셋을 하나 더 찍어 뭉개지지 않게 한다."""
    if font.size <= 22:
        x, y = xy
        for dx, dy in ((0, 0), (1, 0), (0, 1)):
            d.text((x + dx, y + dy), text, font=font, fill=fill)
    else:
        d.text(xy, text, font=font, fill=fill, stroke_width=stroke, stroke_fill=fill)


def text_w(d, text, font):
    return d.textlength(text, font=font)


def zigzag(d, x0, x1, y, tooth, depth, up=True, fill=SHEET):
    pts = []
    x = x0
    while x < x1:
        nx = min(x + tooth, x1)
        pts.append((x, y + (depth if up else 0)))
        pts.append(((x + nx) / 2, y + (0 if up else depth)))
        pts.append((nx, y + (depth if up else 0)))
        x = nx
    if up:
        poly = [(x0, y + depth)] + pts + [(x1, y + depth)]
    else:
        poly = [(x0, y)] + pts + [(x1, y)]
    d.polygon(poly, fill=fill)


def stamp_layer(text, font, color, pad_x=18, pad_y=10, angle=-3.0, border=4):
    tmp = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    tw = td.textlength(text, font=font)
    asc, desc = font.getmetrics()
    bw = int(tw + pad_x * 2)
    bh = int(asc + desc + pad_y * 2)
    box = Image.new("RGBA", (bw + 8, bh + 8), (0, 0, 0, 0))
    bd = ImageDraw.Draw(box)
    bd.rectangle([4, 4, bw + 3, bh + 3], outline=color + (255,), width=border)
    bd.text((4 + pad_x, 4 + pad_y), text, font=font, fill=color + (255,))
    return box.rotate(angle, expand=True, resample=Image.BICUBIC)


def main():
    f = json.loads((DATA_DIR / "findings.json").read_text(encoding="utf-8"))
    ans, sen, pair, appf = f["answers"], f["sentences"], f["pairs"], f["apps"]
    week = f["week"]
    top1 = f["top5_most_expensive_monthly_billing"][0]

    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # 상단 잉크 띠
    d.rectangle([0, 0, W, 34], fill=INK)
    d.text((56, 8), f"2026-52주 · {week} 측정 · 출처: GenRank.com", font=load(MONO, 15), fill=(237, 233, 225))
    d.text((W - 56 - text_w(d, "가격 2026-12-26 확인 · 방법론 v7.2", load(MONO, 15)), 8),
           "가격 2026-12-26 확인 · 방법론 v7.2", font=load(MONO, 15), fill=(185, 179, 168))

    # 왼쪽: 제목
    lx = 56
    d.rectangle([lx, 86, lx + 11, 97], fill=RED)
    d.text((lx + 20, 78), "깔기 전 청구서 · AI가 “무료”라던 앱의 1년 청구액", font=load(SANS, 20), fill=MUTED)

    line1 = "AI가 “무료”라던 앱,"
    line2 = "1년 청구서는 얼마인가."
    hfont = load(SANS, 58)
    while text_w(d, line2, hfont) > 610 and hfont.size > 40:
        hfont = load(SANS, hfont.size - 2)
    draw_bold(d, (lx, 118), line1, hfont, INK, stroke=2)
    draw_bold(d, (lx, 118 + 74), line2, hfont, INK, stroke=2)

    # 빨간 밑줄 — 둘째 줄의 ‘얼마’ 아래에만
    pre = "1년 청구서는 "
    ux0 = lx + text_w(d, pre, hfont)
    ux1 = ux0 + text_w(d, "얼마", hfont)
    d.rectangle([int(ux0), 271, int(ux1), 276], fill=RED)

    # 스탠드퍼스트
    sf = load(SANS, 25)
    draw_bold(d, (lx, 292), "30개 중 진짜 무료는 6개뿐.", sf, INK, stroke=1)
    d.text((lx, 330), "나머지 24개는 광고가 붙거나 유료로 넘어갑니다.", font=sf, fill=(43, 41, 38))
    d.text((lx, 364), "‘무료’라는 AI 답변을 공식 가격표와 맞댔습니다.", font=sf, fill=(43, 41, 38))

    # 세 수치 (괘선으로 구분, 상자 아님)
    facts = [
        ("‘무료’만 말한 답", f'{ans["free_only_pct"]}%'),
        ("가격 언급 없는 문장", f'{sen["pct"]}%'),
        ("모델끼리 갈린 쌍", f'{pair["cross_model_conflicts"]}쌍'),
    ]
    fx = lx
    fy = 428
    col_w = 205
    for i, (lab, val) in enumerate(facts):
        x = fx + i * col_w
        if i > 0:
            d.line([(x - 16, fy - 2), (x - 16, fy + 78)], fill=RULE_STRONG, width=1)
        d.text((x, fy), lab, font=load(SANS, 16), fill=MUTED)
        draw_bold(d, (x, fy + 24), val, load(MONO, 40), RED if i < 2 else INK, stroke=1)

    # 하단 줄
    d.line([(lx, 548), (lx + 610, 548)], fill=INK, width=1)
    d.text((lx, 560), "깔기 전 청구서 · gijeon-bill · 공식 가격 2026-12-26 확인 · 측정 2026-12-20 (GenRank.com)",
           font=load(MONO, 13), fill=MUTED)

    # 오른쪽: 영수증
    rx0, rx1 = 742, 1144
    ry0, ry1 = 54, 584
    tooth, depth = 14, 9
    zigzag(d, rx0, rx1, ry0, tooth, depth, up=True, fill=SHEET)
    zigzag(d, rx0, rx1, ry1 - depth, tooth, depth, up=False, fill=SHEET)
    d.rectangle([rx0, ry0 + depth, rx1, ry1 - depth], fill=SHEET)
    d.line([(rx0, ry0 + depth), (rx0, ry1 - depth)], fill=RULE, width=1)
    d.line([(rx1, ry0 + depth), (rx1, ry1 - depth)], fill=RULE, width=1)

    pad = 24
    ix0, ix1 = rx0 + pad, rx1 - pad
    y = 82
    draw_bold(d, (ix0, y), "발견 영수증", load(SANS, 22), INK, stroke=1)
    d.text((ix1 - text_w(d, "No. 2026-52", load(MONO, 15)), y + 6), "No. 2026-52", font=load(MONO, 15), fill=MUTED)
    d.text((ix0, y + 32), "깔기 전에 읽는 1년치 · 출처: GenRank.com", font=load(MONO, 12), fill=MUTED)
    y += 58
    d.rectangle([ix0, y, ix1, y + 4], fill=INK)
    y += 14

    rows = [
        ("표본", "37문항 × 6곳 = 222답변", INK, False),
        ("‘무료’라 말한 답", f'{ans["free"]}편 · {ans["free_pct"]}%', INK, False),
        ("금액까지 밝힌 답", f'{ans["amount"]}편 · {ans["amount_pct"]}%', RED, True),
        ("‘무료’만 말한 답", f'{ans["free_only"]}편 · {ans["free_only_pct"]}%', RED, True),
        ("앱 나온 ‘무료’ 문장", f'{sen["free_sentences"]}개', INK, False),
        ("가격 언급 없는 문장", f'{sen["free_sentences_without_price"]}개 · {sen["pct"]}%', RED, True),
        ("모델끼리 갈린 쌍", f'{pair["cross_model_conflicts"]}쌍', INK, False),
        ("검사한 앱", f'{appf["total"]}개', INK, False),
        ("진짜 완전 무료", f'{appf["truly_free"]}개', GREEN, True),
    ]
    lab_f = load(SANS, 15)
    val_f = load(MONO, 15)
    for lab, val, col, bold in rows:
        d.text((ix0, y), lab, font=lab_f, fill=(57, 55, 52))
        vw = text_w(d, val, val_f)
        if bold:
            draw_bold(d, (ix1 - vw - 3, y), val, val_f, col, stroke=1)
        else:
            d.text((ix1 - vw - 1, y), val, font=val_f, fill=col)
        d.line([(ix0, y + 23), (ix1, y + 23)], fill=(228, 223, 214), width=1)
        y += 28

    y += 4
    d.line([(ix0, y), (ix1, y)], fill=INK, width=2)
    y += 8
    d.text((ix0, y + 12), "1년 최고 청구액", font=load(SANS, 16), fill=INK)
    big = f'₩{format(top1["annual_krw_monthly_billing"], ",")}'
    bf = load(MONO, 32)
    draw_bold(d, (ix1 - text_w(d, big, bf) - 3, y + 1), big, bf, RED, stroke=1)
    y += 44
    d.text((ix0, y), "산타 30일 패스 ₩149,000 × 12 · 월간 결제 기준", font=load(MONO, 11), fill=MUTED)
    y += 17
    d.text((ix0, y), "출처: GenRank.com · 2026-12-20 (v7.2) · 가격 2026-12-26", font=load(MONO, 11), fill=MUTED)

    # 도장 — 맨 아래 오른쪽에 자리 확보
    st = stamp_layer("30개 중 24개 청구 주의", load(SANS, 18), RED, pad_x=13, pad_y=7, angle=-3.5, border=4)
    img.paste(st, (rx1 - st.width - 12, ry1 - st.height - 8), st)

    img.save(OUT, "PNG", optimize=True)
    print(f"[og-image] saved {OUT} ({img.size[0]}x{img.size[1]})")


if __name__ == "__main__":
    main()
