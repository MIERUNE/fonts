"""Noto Sans CJK JP Regular / Bold のグリフPBFに、欠けている文字だけを他のNotoフォントから足す。

方針
- 既存のグリフ（Noto Sans CJK JP）は必ず優先し、バイト列を1バイトも変えない。
- 追加するのは、5系のMapLibre（文字を1つずつ並べるだけ）でも崩れずに読める文字ブロックだけ。
  結合や並べ替えが必要な文字（インド系、クメール、ミャンマー、チベット、モンゴル）と、
  右から左に書く文字（アラビア、ヘブライ）は足さない。
- 追加グリフのベースラインは、Noto Sans CJK JP に合わせて上下にずらす（フォントごとにアセンダーが違うため）。

使い方: python3 -I merge.py <既存フォントのルート> <生成済みPBFのルート> <ソースTTFのフォルダ> <出力先>
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pbf  # noqa: E402
from fontTools import unicodedata as ud  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402

EXISTING, BUILT, SRC, OUT = sys.argv[1:5]

# Noto Sans CJK JP の hhea アセンダー（1000 units/em）。既存PBFのベースライン（H の top-height = -28）と整合する値。
CJK_ASCENT = 1160
EM_PX = 24  # グリフPBFは24pxで作られている

# 追加元のフォント（優先順）。{weight} は Regular / Bold。
SOURCES = ["NotoSans", "NotoSansThai", "NotoSansLao", "NotoSansArmenian", "NotoSansGeorgian", "NotoSansEthiopic"]

ALLOWED_BLOCKS = {
    # ラテン・ギリシャ・キリル
    "Basic Latin", "Latin-1 Supplement", "Latin Extended-A", "Latin Extended-B", "IPA Extensions",
    "Spacing Modifier Letters", "Combining Diacritical Marks", "Greek and Coptic", "Cyrillic",
    "Cyrillic Supplement", "Phonetic Extensions", "Phonetic Extensions Supplement",
    "Combining Diacritical Marks Supplement", "Latin Extended Additional", "Greek Extended",
    "Latin Extended-C", "Latin Extended-D", "Latin Extended-E", "Cyrillic Extended-A",
    "Cyrillic Extended-B", "Cyrillic Extended-C", "Modifier Tone Letters", "Combining Half Marks",
    # 句読点・通貨など
    "General Punctuation", "Superscripts and Subscripts", "Currency Symbols", "Letterlike Symbols", "Number Forms",
    # その他、並べるだけで読める文字
    "Thai", "Lao", "Armenian", "Georgian", "Georgian Supplement", "Georgian Extended",
    "Ethiopic", "Ethiopic Supplement", "Ethiopic Extended", "Ethiopic Extended-A",
}

report = {"targets": {}, "allowed_blocks": sorted(ALLOWED_BLOCKS), "sources": {}}

for weight in ("Regular", "Bold"):
    target = f"Noto Sans CJK JP {weight}"
    src_dir = os.path.join(EXISTING, target)
    out_dir = os.path.join(OUT, target)
    os.makedirs(out_dir, exist_ok=True)

    # 追加元ごとのベースライン補正（px）
    shifts = {}
    for s in SOURCES:
        f = TTFont(os.path.join(SRC, f"{s}-{weight}.ttf"), lazy=True)
        asc = f["hhea"].ascent * 1000 / f["head"].unitsPerEm
        shifts[s] = round((asc - CJK_ASCENT) * EM_PX / 1000)
        report["sources"][f"{s}-{weight}"] = {
            "version": f["name"].getDebugName(5), "ascent": f["hhea"].ascent, "top_shift_px": shifts[s]}

    info = {"changed_ranges": {}, "added_by_block": {}, "added_by_source": {}, "unchanged_files": 0}
    for i in range(256):
        a = i * 256
        name = f"{a}-{a + 255}.pbf"
        stacks = pbf.read(os.path.join(src_dir, name))
        assert len(stacks) == 1
        st_name, st_range, existing = stacks[0]

        added = {}
        for s in SOURCES:
            p = os.path.join(BUILT, f"{s}-{weight}", name)
            if not os.path.exists(p):
                continue
            for _, _, glyphs in pbf.read(p):
                for cp, gb in glyphs.items():
                    if cp in existing or cp in added:
                        continue
                    if not (a <= cp <= a + 255):
                        continue
                    block = ud.block(chr(cp))
                    if block not in ALLOWED_BLOCKS:
                        continue
                    added[cp] = pbf.shift_top(gb, shifts[s])
                    info["added_by_block"][block] = info["added_by_block"].get(block, 0) + 1
                    info["added_by_source"][s] = info["added_by_source"].get(s, 0) + 1

        if not added:
            shutil.copyfile(os.path.join(src_dir, name), os.path.join(out_dir, name))
            info["unchanged_files"] += 1
            continue

        merged = dict(existing)
        merged.update(added)
        pbf.write(os.path.join(out_dir, name), st_name, st_range, merged)
        info["changed_ranges"][name] = {"existing": len(existing), "added": len(added)}

    # フォント以外のファイル（OFL.txt など）はそのまま写す
    for fn in os.listdir(src_dir):
        if not fn.endswith(".pbf"):
            shutil.copyfile(os.path.join(src_dir, fn), os.path.join(out_dir, fn))
    info["total_added"] = sum(v["added"] for v in info["changed_ranges"].values())
    report["targets"][target] = info

with open(os.path.join(OUT, "merge_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
for t, info in report["targets"].items():
    print(t, "追加グリフ:", info["total_added"], "変更した範囲:", len(info["changed_ranges"]), "変更なしのファイル:", info["unchanged_files"])
