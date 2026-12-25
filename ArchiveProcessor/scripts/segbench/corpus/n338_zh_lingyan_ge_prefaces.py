#!/usr/bin/env python3
"""Stage N338 — Liu Yuan's Lingyan ge (1668–1669) woodblock calligraphic prefaces.

Source: Anne Burkus-Chasson (2010), *Through a Forest of Chancellors: Fugitive
Histories in Liu Yuan's Lingyan ge, an Illustrated Book from Seventeenth-Century
Suzhou*, Harvard-Yenching Institute Monographs 66 (Cambridge, MA: Harvard
University Asia Center / Brill), Appendix pp. 258–273 (PDF pp. 290–305).
ISBN 978-0-674-03280-4 / e-ISBN 978-1-68417-050-0.

Twelve unique full-page 17th-century Qing Suzhou woodblock-carved calligraphic
preface leaves (1668–1669, carved by Zhu Gui / 朱圭 for Wumen Zhuhu tang /
吳門柱笏堂) spanning five distinct calligraphers (Xiao Zhen, Tong Pengnian,
Shen Bai, Yuan Fang, Liu Yuan) plus Zhu Gui's colophon. Paired with the
book's scholarly Classical Chinese transcriptions (Burkus-Chasson 2010),
stripped of modern editorial punctuation, split one line per vertical column
(right-to-left, top-to-bottom), NFC normalized, with visually verified
typesetting typos corrected.

Licence: modern scholarly edition (Harvard-Yenching / Brill 2010) accessed via
Stanford EZproxy -> private evaluation only, `publish_image=false`,
`licence_permits_images=false`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from PIL import Image

STRATUM = "N338"
SOURCE = "brill-lingyan-ge-prefaces-1669"
MAX_LONG_EDGE = 2048
JPEG_QUALITY = 90

EDITION_URL = "https://brill.com/display/title/58560"
DOI_URL = "https://doi.org/10.1163/9781684170500"
COLLECTION = (
    "Anne Burkus-Chasson (2010), Through a Forest of Chancellors: Fugitive Histories "
    "in Liu Yuan's Lingyan ge, an Illustrated Book from Seventeenth-Century Suzhou "
    "(Harvard-Yenching Institute Monographs 66, Harvard University Asia Center / Brill), "
    "Appendix (1668–1669 Suzhou woodblock-carved calligraphic prefaces)."
)
CONVENTION = (
    "UTF-8 NFC Traditional Chinese (Hant), one line per vertical woodblock column "
    "(right-to-left, top-to-bottom). Base text from Burkus-Chasson (2010) Appendix "
    "scholarly transcriptions (external-human-unreviewed, Tier 2). Modern editorial "
    "punctuation, quotes, and author-seal glosses omitted (the 1668–1669 woodblocks "
    "are unpunctuated). Calligraphic variant glyph 季 -> 年 and 旹 -> 時 follow the "
    "scholarly edition's standard Unicode normalization. Visually verified PDF "
    "typesetting typos corrected: 歷歷為->歷歷焉 (p290), 鳴呼->嗚呼 (p290), "
    "大低->大抵 (p292), 靈异->靈異 (p294), 檀長->擅長 (p296), 异->異 (p298), "
    "班孟監->班孟堅 (p298), 虎->虎頭 (p298), 浦湘->瀟湘 (p298), 小虫->小蟲 (p298), 一住六戴->一住六載 (p302), "
    "志為->志焉 (p303), 毌->毋 (p303)."
)
CONTAMINATION = (
    "Unlikely in OCR training sets: scans are extracted from a 2010 copyrighted "
    "Harvard-Yenching/Brill monograph downloaded via Stanford EZproxy. Classical "
    "prefaces may appear in literary anthologies, though the carved Suzhou woodblock "
    "calligraphic leaves are visually distinct. Verified by CHURRO-DS audit."
)

# Each entry: (page_id, pdf_page, raw_filename, doc_date, kind, lines)
PAGES: list[tuple[str, int, str, str, str, list[str]]] = [
    (
        "p290_pref1_1",
        290,
        "page_290-000.png",
        "1669",
        "Qing woodblock calligraphic preface — Xiao Zhen (1669), leaf 1 (regular kaishu with seal)",
        [
            "序",
            "過吳門伴阮劉子以凌煙閣",
            "圖至曰此某三年來所晨夕",
            "北面者也遲之又久而其人",
            "始出請質之先生而後問世",
            "予披圖但見所謂二十四公",
            "者不言笑而具鬚眉無血肉",
            "而有生氣並劉子心目無一",
            "不歷歷焉呼之欲出嗚呼技",
            "至此絕矣劉子曰吾更欲進",
        ],
    ),
    (
        "p291_pref1_2",
        291,
        "page_291-000.png",
        "1669",
        "Qing woodblock calligraphic preface — Xiao Zhen (1669), leaf 2 (regular kaishu with seals)",
        [
            "功名而上之也其後圖六幅",
            "予尚未見然其意念深矣昔",
            "人讀摩詰詩有畫子美詩是",
            "史今閱此圖技也進乎道矣",
            "畫筆云乎哉因肅二十四公",
            "于座弁其首仍以質之劉子",
            "康熙八年巳酉中秋亦夢居",
            "士晉安蕭震識",
        ],
    ),
    (
        "p292_pref2_1",
        292,
        "page_292-000.png",
        "1668",
        "Qing woodblock calligraphic preface — Tong Pengnian (1668), leaf 1 (running-cursive xingshu in cartouche columns)",
        [
            "序",
            "劉子在門牆有年矣一日與",
            "語曰數年來見子所為染",
            "繪者不一體體不一致或萬",
            "山疊翠如北苑或蕭疏",
            "平遠如雲林或修翎",
            "摩空如道君或煙雲",
            "滴翠蒼虯枯石如與可",
            "子瞻大抵縱橫於南北",
            "二家而以神行以意",
        ],
    ),
    (
        "p293_pref2_2",
        293,
        "page_293-000.png",
        "1668",
        "Qing woodblock calligraphic preface — Tong Pengnian (1668), leaf 2 (running-cursive xingshu in cartouche columns)",
        [
            "運然不作牛毛鐵線鬚眉",
            "面目豈尺有所短耶",
            "劉子曰唯唯否否越歲餘秋",
            "澄氣爽柦步柱笏堂",
            "與劉子閒譚今古即就",
            "寢其齋竹影碎月蛩",
            "吟怯露忽紅光滿室簪",
            "纓袍笏者二三十人與王公",
            "等上坐漢壽亭侯諸",
            "事業忠節凜凜竦骨",
        ],
    ),
    (
        "p294_pref2_3",
        294,
        "page_294-000.png",
        "1668",
        "Qing woodblock calligraphic preface — Tong Pengnian (1668), leaf 3 (running-cursive xingshu in cartouche columns)",
        [
            "須臾大士降印證菩提",
            "皈首而退神靡氣悚",
            "至不成寐達旦起視案",
            "間無他物惟劉子所畫凌",
            "煙功臣圖一帙精巧工密栩",
            "栩欲生宜其靈異乃爾常",
            "見陳章侯水滸圖畫",
            "則神矣窈美其取意",
            "涼薄今劉子直欲舉一",
            "世功名之士進之以忠節",
        ],
    ),
    (
        "p295_pref2_4",
        295,
        "page_295-000.png",
        "1668",
        "Qing woodblock calligraphic preface — Tong Pengnian (1668), leaf 4 (running-cursive xingshu with seals)",
        [
            "印之菩提豈曰小補",
            "之哉亟為授梓以公",
            "海內",
            "時",
            "康熙七年戊申秋八月",
            "三韓佟彭年題",
        ],
    ),
    (
        "p296_pref3_1",
        296,
        "page_296-000.png",
        "1668-1669",
        "Qing woodblock calligraphic preface — Shen Bai (c. 1668–1669), leaf 1 (semi-cursive xingkai with seal)",
        [
            "題辭",
            "吾友伴阮劉子天才雋上文",
            "翰獨步一時讀書之餘娛情",
            "繪事山水人物花鳥種種擅",
            "長右丞文敏而後如劉子者",
            "罕見其儔也茲所作凌煙閣",
            "功臣圖冠以大士關真君像集",
            "少陵句贊之命意既高筆",
            "墨既高洵不朽名蹟已昔李伯時",
            "畫馬秀鐵訶之謂當墮馬腹",
            "中伯時懼去而畫佛章侯",
            "之寫水滸其去畫馬幾何劉",
        ],
    ),
    (
        "p297_pref3_2",
        297,
        "page_297-000.png",
        "1668-1669",
        "Qing woodblock calligraphic preface — Shen Bai (c. 1668–1669), leaf 2 (semi-cursive xingkai with seals)",
        [
            "子進而之勳名又進而之忠",
            "義又進而之無上菩提不特",
            "自寄其嚮往將令閱斯",
            "圖者之漸次證入也若祗作",
            "畫像觀不幾負劉子也",
            "哉精妙",
            "雲間弟沈白賁園氏題于",
            "吳門怡老園之擷芳亭",
        ],
    ),
    (
        "p298_pref4_1",
        298,
        "page_298-000.png",
        "1668-1669",
        "Qing woodblock calligraphic preface — Yuan Fang (c. 1668–1669), leaf 1 (dense 21-column cursive xingshu/caoshu)",
        [
            "序",
            "日月四時煙雲雨雪陰晴曉暮天之異其致也山川崖谷鳥獸虫",
            "魚草木亭臺地之異其形也豐瘠修短擎拳跛踦步立寢興喜怒",
            "憂悲人之異其態也有所觸於目而得於心皆可以文可以詩可",
            "以書可以畫漢之司馬子長班孟堅其山之嶽水之海也降此而",
            "為六朝之麗藻為八大家之清嚴或得其流之清或得其流之濁",
            "皆為天地發其文章者也魏晉之鍾元常王右軍父子其珠之夜",
            "光劍之剸犀也下此而顏柳之筋骨蘇米之排宕或本之正宗或",
            "得之變化皆為天地傳其書法也唐之杜少陵李供奉其千仞",
            "之鳳凰百尺之豫章也他如高岑之悲壯錢劉之曠瞻秦李之山",
            "林臺閣皆為天地佈其吟詠者也至如虎頭北苑黃李諸家之畫",
            "無非得天地自然之景色以為點染然而能文者不必其能詩",
            "能詩者不必其能書能畫乃有兼而有之且音律篆刻之無不極其",
            "精妙者其惟吾友伴阮捷則輕舟之放浪乎中流奇則老峰之夭",
            "矯乎天漢忽闔忽闢忽斷忽連者伴阮文也太華之巔突出飛泉",
            "東海之波修開殿閣有時筆墨酣舞若禽擲而魚騰有時神氣斂",
            "怡若青松白石者伴阮詩也詭然而蛟龍翔蔚然而虎豹躍或健",
            "若鷹迴或滑若兔脫所謂一點一畫有枯藤墮石之勢者伴阮書",
            "也有時引我於武夷九曲有時置我於瀟湘煙雨有時坐我於羅",
            "浮夜月有時細柳爭妍而鶯聲如聞其滑有時百草鋪茵而小蟲",
            "如見其躍且鳴者伴阮之畫無不各臻於化境而凌煙一圖尤為",
        ],
    ),
    (
        "p299_pref4_2",
        299,
        "page_299-000.png",
        "1668-1669",
        "Qing woodblock calligraphic preface — Yuan Fang (c. 1668–1669), leaf 2 (cursive xingshu/caoshu with seals)",
        [
            "工巧絕倫誠仰觀俯察於天地有得於中而發之於文章詩賦之",
            "餘以新天下之耳目以勵天下之志節其有功於世道人心也豈",
            "涉鮮哉史遷作世家列傳摸寫人物鬚眉如見聲咳如聞自龍門",
            "而後作傳記者僅得其世系功業而面目不復夢見伴阮是帙奕",
            "奕生動而寓褒貶於筆底進忠義於正果是絕大學問絕大文事",
            "俱可於此中參悟吾為龍門之文龍門之畫也伴阮之畫伴阮之",
            "文也當是凌煙世家一部見者勿作人物觀",
            "慈谿同學弟袁鈁",
        ],
    ),
    (
        "p302_pref5_1",
        302,
        "page_302-000.png",
        "1668",
        "Qing woodblock calligraphic preface — Liu Yuan self-preface (1668), leaf 1 (ornate cloud border, kaixing)",
        [
            "自敘",
            "小子源幼孤食貧出就鄉塾絃誦之功未克深研而癖好古人圖畫",
            "苦心摸索能知其所以然者稍長喜以尺幅自娛或千里漣漪或層",
            "峰縹緲或白雲紅樹或細葉疏花日成一圖圖必盡意既而浪遊海",
            "內洒掃王公大人之門縱覽山川幾經領略覺尺幅所見微有",
            "異同則又反而求之先民遺翰與夫時賢雋筆坐臥其間益知茲事",
            "之難似有天為而不可強也壬寅秋萍泊姑蘇侍立壽民佟夫子",
            "門牆一住六載客窗燈火中偶覽陳章侯所畫水滸三十六人見其",
            "古法謹嚴姿神奇秀輒深向往獨惜陳公精筆妙墨不以表著忠良",
            "而顧有取於綠林之豪客則何為者也不揣效顰別為凌煙功臣一",
            "冊而以大士之慈悲帝君之忠烈冠於簡端聊以紀風雲之盛立仁",
            "義之極詩則集之工部字則倣之諸家未敢參以己臆云爾夫以陳",
            "公之筆墨固非小子源之所能幾其萬一然而退水滸而進凌煙更",
            "由凌煙而進之賢聖進之菩薩觀是圖者置身將相之林印證菩提",
        ],
    ),
    (
        "p303_pref5_2",
        303,
        "page_303-000.png",
        "1668",
        "Qing woodblock calligraphic preface — Liu Yuan self-preface (1668), leaf 2 + Zhu Gui carver colophon",
        [
            "之鏡余小子實有深志焉以質當世之",
            "大人先生其無曰劉源猶有尺幅之見者存也",
            "時",
            "康熙七年正月望日中州劉源識",
            "圭世儒業家貧未就苦心剞劂將托於當代",
            "之善書畫者以售其末技戊申秋",
            "伴翁劉先生以凌煙圖授梓圭竊幸得附",
            "先生之後庶幾驥尾青雲榮施簡末以正",
            "當世知者其毋哂焉吳門朱圭敬鐫",
        ],
    ),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stage(raw_dir: Path, out_dir: Path, stratum: str = STRATUM) -> list[dict[str, Any]]:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []

    for page_id, pdf_page, raw_name, doc_date, kind, lines in PAGES:
        src = raw_dir / raw_name
        if not src.exists():
            raise FileNotFoundError(f"missing extracted raw image: {src}")
        src_bytes = src.read_bytes()
        src_sha = sha256_bytes(src_bytes)

        with Image.open(src) as im:
            gray = im.convert("L")
            w, h = gray.size
            if max(w, h) > MAX_LONG_EDGE:
                scale = MAX_LONG_EDGE / max(w, h)
                gray = gray.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
            out_w, out_h = gray.size
            img_name = f"{SOURCE}__{page_id}.jpg"
            img_path = pages_dir / img_name
            gray.save(img_path, format="JPEG", quality=JPEG_QUALITY, optimize=True)

        img_sha = sha256_bytes(img_path.read_bytes())

        cleaned = [unicodedata.normalize("NFC", ln.strip()) for ln in lines if ln.strip()]
        truth = "\n".join(cleaned) + "\n"
        txt_name = f"{SOURCE}__{page_id}.txt"
        txt_path = pages_dir / txt_name
        txt_bytes = truth.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        rows.append({
            "collection": COLLECTION,
            "contamination": CONTAMINATION,
            "convention": CONVENTION,
            "doc_type": "print",
            "document_date": doc_date,
            "doi_url": DOI_URL,
            "edition_url": EDITION_URL,
            "era": "Qing dynasty (1668–1669, Suzhou woodblock print)",
            "gt_origin": "external-human-unreviewed",
            "height": out_h,
            "image_sha256": img_sha,
            "image_url": f"{EDITION_URL}#pdf_page={pdf_page}",
            "item_url": EDITION_URL,
            "kind": kind,
            "language": "Classical Chinese",
            "licence": "Modern scholarly edition (Harvard-Yenching / Brill 2010, EZproxy); 1668–1669 woodblock original public domain; private evaluation only.",
            "licence_permits_images": False,
            "page_id": page_id,
            "publication_city": "Suzhou",
            "publication_country": "China",
            "publish_image": False,
            "reference_url": EDITION_URL,
            "script": "Hant",
            "source": SOURCE,
            "source_filename": raw_name,
            "source_image_sha256": src_sha,
            "source_page": f"PDF p.{pdf_page}",
            "source_work": f"Burkus-Chasson (2010), Lingyan ge Appendix — {kind}",
            "stratum": stratum,
            "tier4_track": "t1-t2-print-3x",
            "truth_chars": len(re.sub(r"\s+", "", truth)),
            "truth_lines": len(cleaned),
            "truth_sha256": sha256_bytes(txt_bytes),
            "width": out_w,
        })

    pairs_path = out_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--stratum", default=STRATUM)
    args = ap.parse_args()
    rows = stage(args.raw_dir, args.out_dir, stratum=args.stratum)
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(f"Staged {len(rows)} pages ({total_lines} lines, {total_chars} chars) -> {args.out_dir}")
    for r in rows:
        print(f"  {r['page_id']:14s} {r['width']}x{r['height']} lines={r['truth_lines']:2d} chars={r['truth_chars']:3d}  {r['document_date']}")


if __name__ == "__main__":
    main()
