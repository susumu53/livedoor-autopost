import os
import re
import json
import sys
import datetime
import requests
import xml.sax.saxutils as saxutils
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv

from dmm_client import DMMClient
from curation_engine import sanitize_text
from monetize_helper import build_monetize_section
from gemini_helper import (
    call_gemini_rest,
    clean_prose_to_html,
    extract_json_dict,
    load_json_safe,
    plain_text_len,
    save_json_atomic,
    truncate_utf8_bytes,
)

load_dotenv()

HISTORY_FILE = os.path.join(os.path.dirname(__file__), "single_review_history.json")
DRAFT_FILE = os.path.join(os.path.dirname(__file__), "single_review_draft.json")

SINGLE_REVIEW_PARTS = [
    {
        "key": "part1_intro_story",
        "label": "導入・あらすじ世界観・主演キャスト深掘り",
        "min_total_chars": 1200,
        "field_mins": {
            "catchphrase": 15,
            "intro": 300,
            "story": 350,
            "cast_analysis": 350,
        },
        "instruction": """以下のJSONキーのみを含む厳密なJSONオブジェクトを返してください：
{
  "catchphrase": "作品の本質を突いた魅力的な1行キャッチコピー（35〜60文字）",
  "intro": "作品の導入文。なぜ今この作品が注目されているのか、キャストの魅力や市場での立ち位置を含めて引き込む文章（400〜550文字、\\n\\nで段落分け）",
  "story": "あらすじとシチュエーション設定の深掘り解説。ネタバレに配慮しつつ、設定の面白さ・舞台装置・心理的緊張感を丁寧に伝える（450〜650文字、\\n\\nで段落分け）",
  "cast_analysis": "主演キャストの魅力深掘り。ビジュアル・佇まい・声や間の使い方・表情のグラデーション・過去作との違いや新境地を具体的に解説（450〜650文字、\\n\\nで段落分け）"
}""",
    },
    {
        "key": "part2_highlights",
        "label": "5大注目見どころ・演出＆カメラワーク分析",
        "min_total_chars": 1600,
        "field_mins": {
            "direction_analysis": 350,
        },
        "min_highlights": 4,
        "min_highlight_text": 200,
        "instruction": """以下のJSONキーのみを含む厳密なJSONオブジェクトを返してください：
{
  "highlights": [
    {"title": "① 導入・距離感の構築に関する見出し（18〜32文字）", "text": "具体的な見どころ・表情・テンポ・空気感の詳細解説（260〜360文字）"},
    {"title": "② 演技や感情変化に関する見出し（18〜32文字）", "text": "視線・仕草・声のトーンなど繊細な演技面の詳細解説（260〜360文字）"},
    {"title": "③ シチュエーション演出に関する見出し（18〜32文字）", "text": "舞台・照明・音響・小道具・構図のこだわり詳細解説（260〜360文字）"},
    {"title": "④ 転換点・山場に関する見出し（18〜32文字）", "text": "流れが一変する決定的な場面と高揚感の詳細解説（260〜360文字）"},
    {"title": "⑤ クライマックス＆余韻に関する見出し（18〜32文字）", "text": "終盤の圧倒的カタルシスと観終えた後の満足感の詳細解説（260〜360文字）"}
  ],
  "direction_analysis": "カメラワーク・アングル設計・ライティング・編集リズム・距離感の作り方など、監督・制作陣の演出力を専門的かつ分かりやすく分析した長文（450〜650文字、\\n\\nで段落分け）"
}""",
    },
    {
        "key": "part3_verdict_qa",
        "label": "おすすめ層・注意点・Q&A・5項目スコア・総評",
        "min_total_chars": 900,
        "field_mins": {
            "conclusion": 300,
        },
        "required_score_keys": ["visual", "acting", "direction", "story", "replay"],
        "instruction": """以下のJSONキーのみを含む厳密なJSONオブジェクトを返してください：
{
  "recommended_for": [
    "本作が刺さる具体的な視聴者タイプ1（25〜60文字）",
    "本作が刺さる具体的な視聴者タイプ2（25〜60文字）",
    "本作が刺さる具体的な視聴者タイプ3（25〜60文字）",
    "本作が刺さる具体的な視聴者タイプ4（25〜60文字）"
  ],
  "not_recommended_for": [
    "好みが分かれる可能性があるポイント1（正直で誠実なレビュー視点・25〜60文字）",
    "好みが分かれる可能性があるポイント2（25〜60文字）"
  ],
  "qa_list": [
    {"q": "視聴前に気になるリアルな質問1", "a": "具体的で役立つ丁寧な回答（80〜140文字）"},
    {"q": "視聴前に気になるリアルな質問2", "a": "具体的で役立つ丁寧な回答（80〜140文字）"},
    {"q": "視聴前に気になるリアルな質問3", "a": "具体的で役立つ丁寧な回答（80〜140文字）"}
  ],
  "review_scores": {
    "visual": "1.0〜5.0の数値文字列（例: 4.8）",
    "acting": "1.0〜5.0の数値文字列",
    "direction": "1.0〜5.0の数値文字列",
    "story": "1.0〜5.0の数値文字列",
    "replay": "1.0〜5.0の数値文字列"
  },
  "conclusion": "作品の総評とまとめ。他の類似作と比べたときの強みと、今この作品を手に取るべき理由（380〜520文字、\\n\\nで段落分け）"
}""",
    },
]


def _build_safe_review_title(work_title, actress, max_bytes=240):
    """ライブドアの255バイト制限を確実に守るレビュー記事タイトルを構築"""
    prefix = "【徹底レビュー】『"
    mid = "』の見どころ＆感想！"
    suffix = "の魅力を深掘り解説"
    short_actress = truncate_utf8_bytes(actress or "人気女優", max_bytes=42, suffix="…")
    fixed_bytes = len((prefix + mid + short_actress + suffix).encode("utf-8"))
    avail_for_work = max(24, max_bytes - fixed_bytes)
    short_work = truncate_utf8_bytes(work_title or "", max_bytes=avail_for_work, suffix="…")
    full = f"{prefix}{short_work}{mid}{short_actress}{suffix}"
    return truncate_utf8_bytes(full, max_bytes=max_bytes, suffix="…")


class SingleReviewEngine:
    def __init__(self, blog_id=None, draft_file=None, history_file=None):
        self.livedoor_id = os.getenv("LIVEDOOR_ID")
        self.api_key = os.getenv("LIVEDOOR_API_KEY")
        self.blog_id = blog_id or os.getenv("LIVEDOOR_BLOG_ID", "ranking000")
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        self.model_name = "gemini-3.5-flash"
        self.draft_file = draft_file or DRAFT_FILE
        self.history_file = history_file or HISTORY_FILE
        self.dmm = DMMClient()

    def _load_history(self):
        data = load_json_safe(self.history_file, default=[])
        return data if isinstance(data, list) else []

    def _save_history(self, hist):
        save_json_atomic(self.history_file, hist)

    def _load_draft(self):
        data = load_json_safe(self.draft_file, default=None)
        return data if isinstance(data, dict) else None

    def _save_draft(self, draft):
        draft["updated_at"] = datetime.datetime.now().isoformat(timespec="seconds")
        save_json_atomic(self.draft_file, draft)

    def _clear_draft(self):
        if os.path.exists(self.draft_file):
            try:
                os.remove(self.draft_file)
            except OSError as e:
                print(f"[下書き削除エラー] {e}")

    def upload_image(self, image_source, content_type="image/jpeg"):
        """画像をライブドアブログにアップロードし、livedoor.blogimg.jpの画像URLを返す（OGP・見出し画像用）"""
        image_endpoint = f"https://livedoor.blogcms.jp/atompub/{self.blog_id}/image"
        try:
            image_data = None
            if isinstance(image_source, str) and (image_source.startswith("http://") or image_source.startswith("https://")):
                res = requests.get(image_source, timeout=15)
                if res.status_code == 200:
                    image_data = res.content
                    ct = res.headers.get("Content-Type", "")
                    if "png" in ct:
                        content_type = "image/png"
                    elif "gif" in ct:
                        content_type = "image/gif"
                    elif "webp" in ct:
                        content_type = "image/webp"
                else:
                    return image_source
            elif isinstance(image_source, (bytes, bytearray)):
                image_data = image_source
            else:
                return image_source

            headers = {"Content-Type": content_type}
            resp = requests.post(
                image_endpoint,
                auth=HTTPBasicAuth(self.livedoor_id, self.api_key),
                data=image_data,
                headers=headers,
                timeout=25,
            )
            if resp.status_code in [200, 201]:
                import xml.etree.ElementTree as ET
                root = ET.fromstring(resp.text)
                for elem in root.iter():
                    if elem.tag.endswith("content") and "src" in elem.attrib:
                        uploaded_url = elem.attrib["src"]
                        print(f"[アイキャッチ画像アップロード成功] {uploaded_url}")
                        return uploaded_url
            print(f"[アイキャッチ画像アップロード失敗] ステータス: {resp.status_code}")
        except Exception as e:
            print(f"[画像アップロードエラー] {e}")
        return image_source

    def get_trending_work(self, keyword=None, service="digital", floor="videoa"):
        """投稿済みCIDを除外しておすすめの注目作を1本取得する"""
        hist = self._load_history()
        posted_cids = {str(h.get("cid", "")).strip() for h in hist if isinstance(h, dict) and h.get("cid")}
        if posted_cids:
            print(f"[重複排除] 投稿済み作品CID数: {len(posted_cids)}件", flush=True)

        def pick_unposted(items):
            candidates = [it for it in (items or []) if str(it.get("content_id", "")).strip() not in posted_cids]
            for it in candidates:
                img = it.get("imageURL", {}).get("large")
                samples = it.get("sampleImageURL", {}).get("sample_l", {}).get("image", [])
                if img and samples:
                    return it
            return candidates[0] if candidates else None

        rank_items = self.dmm.get_top_fanza_works(service=service, floor=floor, hits=30, keyword=keyword, sort="rank")
        chosen = pick_unposted(rank_items)
        if chosen:
            return chosen

        # 人気上位がすべて投稿済みの場合は新着順から発掘
        date_items = self.dmm.get_top_fanza_works(service=service, floor=floor, hits=30, keyword=keyword, sort="date")
        chosen = pick_unposted(date_items)
        if chosen:
            return chosen

        return rank_items[0] if rank_items else (date_items[0] if date_items else None)

    def extract_work_details(self, raw_item):
        """APIレスポンスから作品情報を整理・抽出する"""
        raw_title = raw_item.get("title", "")
        title = sanitize_text(raw_title)

        item_info = raw_item.get("iteminfo", {})
        actress_list = [sanitize_text(a.get("name", "")) for a in item_info.get("actress", []) if a.get("name")]
        actress_str = ", ".join(actress_list) if actress_list else "人気女優"

        maker = ", ".join([sanitize_text(m.get("name", "")) for m in item_info.get("maker", []) if m.get("name")])
        label = ", ".join([sanitize_text(l.get("name", "")) for l in item_info.get("label", []) if l.get("name")])
        series = ", ".join([sanitize_text(s.get("name", "")) for s in item_info.get("series", []) if s.get("name")])
        director = ", ".join([sanitize_text(d.get("name", "")) for d in item_info.get("director", []) if d.get("name")])

        samples = raw_item.get("sampleImageURL", {}).get("sample_l", {}).get("image", [])
        if isinstance(samples, str):
            sample_images = [samples]
        else:
            sample_images = samples if samples else []

        prices = raw_item.get("prices", {})
        deliveries = prices.get("deliveries", {}).get("delivery", [])
        price_display = "詳細は公式サイトへ"
        for d in deliveries:
            if d.get("price"):
                price_display = f"{d.get('price')}円〜"
                break

        review = raw_item.get("review", {})
        rating = review.get("average", "4.5")
        review_count = review.get("count", "多数")

        return {
            "content_id": raw_item.get("content_id", ""),
            "title": title,
            "raw_title": raw_title,
            "actress": actress_str,
            "actress_tags": actress_list,
            "maker": maker or "公式メーカー",
            "label": label or "公式レーベル",
            "series": series or "単体作品",
            "director": director or "非公開",
            "date": raw_item.get("date", "配信中"),
            "price": price_display,
            "rating": rating,
            "review_count": review_count,
            "affiliate_url": raw_item.get("affiliateURL", "#"),
            "image_url": raw_item.get("imageURL", {}).get("large", ""),
            "sample_images": sample_images[:10],
        }

    def _build_part_prompt(self, work, part_spec, completed_parts):
        """指定パートの深掘りレビューJSON生成プロンプトを構築"""
        prev_lines = []
        for p in SINGLE_REVIEW_PARTS:
            if p["key"] in completed_parts:
                pdata = completed_parts[p["key"]]
                for k, v in pdata.items():
                    if isinstance(v, str):
                        prev_lines.append(f"- {k}: {re.sub(r'\\s+', ' ', v).strip()[:100]}...")
                    elif k == "highlights" and isinstance(v, list):
                        titles = [str(h.get("title", "")) for h in v if isinstance(h, dict)]
                        prev_lines.append(f"- highlights: {', '.join(titles)}")
        prev_context = "\n".join(prev_lines) if prev_lines else "（冒頭パートです）"

        return f"""あなたは映画やエンターテインメント作品を深く分析・解説するプロのカルチャー評論家・レビューライターです。
以下の作品について、読者が思わず引き込まれ「観る前にここまで深く知れて助かった！」と思える【本格的な長文深掘りレビュー記事】を3パート分割で執筆しています。

【作品情報】
・タイトル: {work['title']}
・出演: {work['actress']}
・メーカー: {work['maker']}
・レーベル: {work['label']}
・シリーズ: {work['series']}
・監督: {work['director']}
・配信日: {work['date']}
・価格帯: {work['price']}
・ユーザー評価: {work['rating']} ({work['review_count']}件)

【すでに執筆済みの内容（同じ表現を繰り返さず自然に繋げてください）】
{prev_context}

【今回執筆するパート】
パート名: {part_spec['label']}
{part_spec['instruction']}

【厳守ルール】
- 厳密なJSONオブジェクトのみを出力すること（コードブロックや前置き不要）。
- 値の中の改行は `\\n\\n` で表現し、ダブルクォーテーション `"` は文章内で極力使わずカギ括弧 `「」`・`『』` を使うこと。
- 過激で露骨すぎる単語は避け、ビジュアル・表情・演技力・演出・カメラワーク・シチュエーションの完成度を知的かつ情熱的に解説すること。
- 定型的な薄っぺらい賞賛は禁止し、作品タイトル・出演者・メーカーの特徴に具体的に根ざした記述にすること。
"""

    def _validate_part_data(self, data, part_spec):
        """パート単位のJSONデータ品質検証。(ok, reason) を返す"""
        if not isinstance(data, dict):
            return False, "JSONデータがdictではありません"

        total_chars = 0
        for field, min_len in part_spec.get("field_mins", {}).items():
            val = data.get(field)
            if not isinstance(val, str):
                return False, f"必須フィールド '{field}' が不足または文字列ではありません"
            length = plain_text_len(val)
            if length < min_len:
                return False, f"フィールド '{field}' の文字数不足 ({length} < {min_len})"
            total_chars += length

        if "min_highlights" in part_spec:
            hl = data.get("highlights")
            if not isinstance(hl, list) or len(hl) < part_spec["min_highlights"]:
                return False, f"highlights の件数不足 (必要: {part_spec['min_highlights']}件以上)"
            for i, item in enumerate(hl, start=1):
                if not isinstance(item, dict):
                    return False, f"highlights[{i}] がdictではありません"
                t_len = plain_text_len(item.get("title", ""))
                x_len = plain_text_len(item.get("text", ""))
                if t_len < 10 or x_len < part_spec.get("min_highlight_text", 180):
                    return False, f"highlights[{i}] の文字数不足 (title={t_len}, text={x_len})"
                total_chars += t_len + x_len

        if part_spec["key"] == "part3_verdict_qa":
            rec = data.get("recommended_for")
            if not isinstance(rec, list) or len(rec) < 3:
                return False, "recommended_for が3件未満です"
            total_chars += sum(plain_text_len(x) for x in rec)

            not_rec = data.get("not_recommended_for")
            if not isinstance(not_rec, list) or len(not_rec) < 2:
                return False, "not_recommended_for が2件未満です"
            total_chars += sum(plain_text_len(x) for x in not_rec)

            qa_list = data.get("qa_list")
            if not isinstance(qa_list, list) or len(qa_list) < 3:
                return False, "qa_list が3件未満です"
            for i, qa in enumerate(qa_list, start=1):
                if not isinstance(qa, dict) or plain_text_len(qa.get("q", "")) < 8 or plain_text_len(qa.get("a", "")) < 40:
                    return False, f"qa_list[{i}] が不完全です"
                total_chars += plain_text_len(qa.get("q", "")) + plain_text_len(qa.get("a", ""))

        req_scores = part_spec.get("required_score_keys")
        if req_scores:
            scores = data.get("review_scores")
            if not isinstance(scores, dict):
                return False, "review_scores が不足またはdictではありません"
            for sk in req_scores:
                sval = str(scores.get(sk, "")).strip()
                try:
                    num = float(sval)
                    if not (1.0 <= num <= 5.0):
                        return False, f"review_scores.{sk} が範囲外 ({sval})"
                except ValueError:
                    return False, f"review_scores.{sk} が数値ではありません ({sval})"

        if total_chars < part_spec.get("min_total_chars", 0):
            return False, f"パート合計文字数不足 ({total_chars} < {part_spec['min_total_chars']})"

        return True, "OK"

    def _compute_review_total_chars(self, review):
        total = 0
        for k in ("catchphrase", "intro", "story", "cast_analysis", "direction_analysis", "conclusion"):
            total += plain_text_len(review.get(k, ""))
        for h in review.get("highlights") or []:
            if isinstance(h, dict):
                total += plain_text_len(h.get("title", "")) + plain_text_len(h.get("text", ""))
        for k in ("recommended_for", "not_recommended_for"):
            for x in review.get(k) or []:
                total += plain_text_len(x)
        for qa in review.get("qa_list") or []:
            if isinstance(qa, dict):
                total += plain_text_len(qa.get("q", "")) + plain_text_len(qa.get("a", ""))
        return total

    def generate_or_resume_draft(self, keyword=None, dry_run=False, discard_draft=False, max_parts_per_run=None):
        """
        3パート分割＋下書き保存・再開対応で深掘りレビュー記事を生成する。
        トークン上限・APIエラー・JSON異常・検証NG時は絶対に定型文を投稿せず、下書きを保存して ('DEFERRED_DRAFT', draft) を返す。
        """
        if discard_draft:
            print("[下書き破棄] 既存の下書きを破棄して新規作成します。", flush=True)
            self._clear_draft()

        draft = self._load_draft()
        if draft and draft.get("status") == "in_progress":
            draft_kw = draft.get("keyword")
            if keyword and draft_kw and keyword != draft_kw:
                print(
                    f"[下書き保護] 未完了の下書き（キーワード: {draft_kw} / 作品: {draft.get('work', {}).get('title', '')[:30]}）が存在するため、"
                    "別キーワードでの上書きを中止します。先に完了させるか --discard-draft を指定してください。",
                    flush=True,
                )
                return "DEFERRED_DRAFT", draft
            work = draft["work"]
            print(
                f"[下書き再開] 前回未完了の深掘りレビューを続きから製作します: 『{work.get('title', '')[:30]}』 "
                f"(完了済み: {len(draft.get('completed_parts', {}))}/{len(SINGLE_REVIEW_PARTS)}パート)",
                flush=True,
            )
        else:
            work_raw = self.get_trending_work(keyword=keyword)
            if not work_raw:
                print("[エラー] レビュー対象作品の取得に失敗しました。", flush=True)
                return "ERROR_NO_WORK", None
            work = self.extract_work_details(work_raw)
            now_iso = datetime.datetime.now().isoformat(timespec="seconds")
            draft = {
                "status": "in_progress",
                "keyword": keyword,
                "work": work,
                "completed_parts": {},
                "attempts": 0,
                "created_at": now_iso,
                "updated_at": now_iso,
                "last_error": None,
            }

        draft["attempts"] = draft.get("attempts", 0) + 1
        self._save_draft(draft)

        completed_parts = draft.setdefault("completed_parts", {})
        processed_this_run = 0

        print("==================================================", flush=True)
        print("【作品深掘りレビュー 製作開始】", flush=True)
        print(f"対象CID: {work.get('content_id')} / 主演: {work.get('actress')}", flush=True)
        print(f"作品タイトル: {work.get('title')}", flush=True)
        print(f"試行回数: {draft['attempts']}回目", flush=True)
        print("==================================================", flush=True)

        for idx, part in enumerate(SINGLE_REVIEW_PARTS, start=1):
            pkey = part["key"]
            if pkey in completed_parts:
                print(f"[パート {idx}/{len(SINGLE_REVIEW_PARTS)}] {part['label']} -> 作成済み（スキップ）", flush=True)
                continue

            if max_parts_per_run is not None and processed_this_run >= max_parts_per_run:
                print(
                    f"[制作途中・次回継続] max_parts_per_run={max_parts_per_run} に到達したため投稿を見送り、下書きを保存しました。",
                    flush=True,
                )
                self._save_draft(draft)
                return "DEFERRED_DRAFT", draft

            print(f"[パート {idx}/{len(SINGLE_REVIEW_PARTS)}] {part['label']} -> 生成中...", flush=True)
            prompt = self._build_part_prompt(work, part, completed_parts)
            try:
                api_res = call_gemini_rest(self.gemini_api_key, prompt, max_output_tokens=16384)
            except Exception as api_err:
                draft["last_error"] = f"API error at {pkey}: {api_err}"
                self._save_draft(draft)
                print(f"[投稿見送り] Gemini APIエラーのため投稿せず下書きを保存しました。次回実行時に続きから製作します。\n  詳細: {api_err}", flush=True)
                return "DEFERRED_DRAFT", draft

            processed_this_run += 1
            finish_reason = api_res["finish_reason"]
            model_used = api_res["model"]
            usage = api_res.get("usage", {})
            print(
                f"  -> model={model_used} / finishReason={finish_reason} / "
                f"usage={usage.get('candidatesTokenCount', '?')} out tokens",
                flush=True,
            )

            if finish_reason == "MAX_TOKENS":
                draft["last_error"] = f"MAX_TOKENS at {pkey}"
                self._save_draft(draft)
                print("[投稿見送り] トークン上限に達したため投稿せず下書きを保存しました。次回実行時にこのパートから再開します。", flush=True)
                return "DEFERRED_DRAFT", draft

            try:
                parsed = extract_json_dict(api_res["text"])
            except Exception as parse_err:
                draft["last_error"] = f"JSON parse error at {pkey}: {parse_err}"
                self._save_draft(draft)
                print(f"[投稿見送り] JSON解析失敗のため投稿せず下書きを保存しました。次回実行時に再試行します: {parse_err}", flush=True)
                return "DEFERRED_DRAFT", draft

            ok, reason = self._validate_part_data(parsed, part)
            if not ok:
                draft["last_error"] = f"Validation failed at {pkey}: {reason}"
                self._save_draft(draft)
                print(f"[投稿見送り] 品質検証NG ({reason}) のため投稿せず下書きを保存しました。次回実行時に再試行します。", flush=True)
                return "DEFERRED_DRAFT", draft

            completed_parts[pkey] = parsed
            draft["last_error"] = None
            self._save_draft(draft)
            print(f"  -> [検証OK] {part['label']} 完了", flush=True)

        review_data = {}
        for p in SINGLE_REVIEW_PARTS:
            review_data.update(completed_parts[p["key"]])

        total_plain = self._compute_review_total_chars(review_data)
        if total_plain < 3800:
            draft["last_error"] = f"Total chars too short ({total_plain} < 3800)"
            self._save_draft(draft)
            print(f"[全体検証NG] 合計文字数が不足しています ({total_plain} < 3800)。投稿を見送り、下書きを保持します。", flush=True)
            return "DEFERRED_DRAFT", draft

        print(f"[全パート完成・検証OK] 合計本文 {total_plain}文字", flush=True)
        return "COMPLETE", {"work": work, "review": review_data, "draft": draft}

    def generate_review_article_html(self, work, review):
        """1作品深掘りレビューの完全なHTMLと安全な240バイト以内タイトル・タグを生成する"""
        title = _build_safe_review_title(work["title"], work["actress"], max_bytes=240)
        category = "作品深掘りレビュー"

        now = datetime.datetime.now()
        date_str = now.strftime("%Y年%m月%d日")

        all_tags = ["作品レビュー", "おすすめ", "徹底解説"]
        if work.get("actress_tags"):
            all_tags.extend(work["actress_tags"])
        if work.get("maker"):
            all_tags.append(work["maker"])
        final_tags = all_tags[:15]

        sample_html = ""
        if work.get("sample_images"):
            sample_html = '<div class="sample-gallery">\n'
            for s_img in work["sample_images"]:
                sample_html += f'  <a href="{work["affiliate_url"]}" target="_blank" rel="noopener"><img src="{s_img}" alt="サンプルシーン" loading="lazy"></a>\n'
            sample_html += "</div>\n"

        rec_html = "".join([f"<li>✅ {item}</li>" for item in review.get("recommended_for", [])])
        not_rec_html = "".join([f"<li>⚠️ {item}</li>" for item in review.get("not_recommended_for", [])])

        highlights_html = ""
        for h in review.get("highlights", []):
            highlights_html += f"""
            <div class="highlight-card">
              <div class="highlight-title">{h.get('title', '')}</div>
              <div class="highlight-text">{clean_prose_to_html(h.get('text', ''))}</div>
            </div>
            """

        qa_html = ""
        for qa in review.get("qa_list", []):
            qa_html += f"""
            <div class="sr-qa-box">
              <div class="sr-qa-q">Q. {qa.get('q', '')}</div>
              <div class="sr-qa-a">A. {qa.get('a', '')}</div>
            </div>
            """

        scores = review.get("review_scores") or {}
        score_items = [
            ("ビジュアル", scores.get("visual", "4.7")),
            ("演技・表情", scores.get("acting", "4.7")),
            ("演出・カメラ", scores.get("direction", "4.6")),
            ("構成・設定", scores.get("story", "4.6")),
            ("リピート度", scores.get("replay", "4.8")),
        ]
        score_grid_html = "".join(
            f'<div class="sr-score-item"><span class="sr-score-num">{val}</span><span class="sr-score-lbl">{lbl}</span></div>'
            for lbl, val in score_items
        )

        style = """
<style>
.review-container {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  color: #2c3e50;
  max-width: 820px;
  margin: 0 auto;
  line-height: 1.85;
}
.review-hero {
  background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
  color: #ffffff;
  padding: 35px 25px;
  border-radius: 16px;
  text-align: center;
  margin-bottom: 30px;
  box-shadow: 0 10px 25px rgba(0,0,0,0.15);
}
.review-hero .badge {
  display: inline-block;
  background: #3b82f6;
  color: #fff;
  font-size: 13px;
  font-weight: bold;
  padding: 4px 14px;
  border-radius: 20px;
  margin-bottom: 12px;
}
.review-hero h1 {
  font-size: 22px;
  margin: 0 0 15px;
  line-height: 1.45;
  color: #ffffff;
}
.review-catchphrase {
  background: rgba(59, 130, 246, 0.15);
  border-left: 4px solid #3b82f6;
  padding: 15px 18px;
  border-radius: 8px;
  font-size: 16px;
  font-weight: bold;
  color: #93c5fd;
  text-align: left;
  margin-top: 15px;
}
.main-package {
  text-align: center;
  margin: 30px 0;
}
.main-package img {
  max-width: 100%;
  height: auto;
  border-radius: 14px;
  box-shadow: 0 8px 30px rgba(0,0,0,0.15);
}
.specs-card {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 22px;
  margin-bottom: 35px;
}
.specs-title {
  font-size: 17px;
  font-weight: bold;
  color: #1e293b;
  margin-bottom: 15px;
  border-bottom: 2px solid #cbd5e1;
  padding-bottom: 8px;
}
.specs-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}
.specs-table th {
  text-align: left;
  color: #64748b;
  padding: 8px 10px;
  width: 110px;
  border-bottom: 1px solid #e2e8f0;
}
.specs-table td {
  color: #1e293b;
  padding: 8px 10px;
  border-bottom: 1px solid #e2e8f0;
}
.section-title {
  font-size: 20px;
  font-weight: bold;
  color: #0f172a;
  border-left: 5px solid #3b82f6;
  padding-left: 12px;
  margin: 35px 0 15px;
}
.section-body {
  background: #ffffff;
  padding: 20px 22px;
  border-radius: 12px;
  border: 1px solid #e2e8f0;
  font-size: 15px;
  line-height: 1.85;
  margin-bottom: 25px;
}
.highlight-card {
  background: #f0f9ff;
  border: 1px solid #bae6fd;
  border-radius: 12px;
  padding: 18px 20px;
  margin-bottom: 16px;
}
.highlight-title {
  font-size: 16px;
  font-weight: bold;
  color: #0284c7;
  margin-bottom: 10px;
}
.highlight-text {
  font-size: 14.5px;
  color: #334155;
  margin: 0;
  line-height: 1.8;
}
.sample-gallery {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
  gap: 10px;
  margin: 20px 0 35px;
}
.sample-gallery img {
  width: 100%;
  height: auto;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
}
.sr-score-card {
  background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
  color: #fff;
  border-radius: 14px;
  padding: 22px;
  margin: 30px 0;
}
.sr-score-title {
  font-size: 16px;
  font-weight: 800;
  text-align: center;
  margin-bottom: 16px;
  color: #bfdbfe;
}
.sr-score-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
  gap: 12px;
}
.sr-score-item {
  background: rgba(255,255,255,0.1);
  border-radius: 10px;
  padding: 12px 8px;
  text-align: center;
}
.sr-score-num {
  display: block;
  font-size: 24px;
  font-weight: 900;
  color: #fbbf24;
}
.sr-score-lbl {
  display: block;
  font-size: 12px;
  color: #e2e8f0;
  margin-top: 4px;
}
.rec-box {
  background: #fdf4ff;
  border: 1px solid #f0abfc;
  border-radius: 12px;
  padding: 20px 24px;
  margin-bottom: 20px;
}
.rec-box ul {
  list-style: none;
  padding: 0;
  margin: 10px 0 0;
}
.rec-box li {
  font-size: 14.5px;
  color: #701a75;
  margin-bottom: 8px;
  line-height: 1.65;
}
.caveat-box {
  background: #fff7ed;
  border: 1px solid #fed7aa;
  border-radius: 12px;
  padding: 18px 22px;
  margin-bottom: 30px;
}
.caveat-box ul {
  list-style: none;
  padding: 0;
  margin: 10px 0 0;
}
.caveat-box li {
  font-size: 14px;
  color: #9a3412;
  margin-bottom: 8px;
  line-height: 1.65;
}
.sr-qa-box {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 16px 18px;
  margin-bottom: 14px;
}
.sr-qa-q {
  font-weight: 800;
  color: #0f172a;
  font-size: 15px;
  margin-bottom: 8px;
  padding-left: 8px;
  border-left: 3px solid #3b82f6;
}
.sr-qa-a {
  font-size: 14.5px;
  color: #334155;
  line-height: 1.75;
}
.cta-banner {
  background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  padding: 30px 25px;
  border-radius: 16px;
  text-align: center;
  margin: 40px 0;
  box-shadow: 0 10px 30px rgba(37, 99, 235, 0.3);
}
.btn-primary {
  display: inline-block;
  background: #f59e0b;
  color: #ffffff !important;
  font-size: 18px;
  font-weight: bold;
  padding: 16px 35px;
  border-radius: 35px;
  text-decoration: none;
  margin-top: 15px;
  box-shadow: 0 4px 15px rgba(245, 158, 11, 0.4);
}
</style>
"""

        html_out = f"""{style}
<div class="review-container">

  <div class="review-hero">
    <span class="badge">FEATURED DEEP-DIVE REVIEW</span>
    <h1>{work['title']}</h1>
    <div style="font-size: 13px; opacity: 0.85;">執筆日: {date_str} ｜ 主演: {work['actress']}</div>
    <div class="review-catchphrase">
      『 {review.get('catchphrase', '')} 』
    </div>
  </div>

  <div class="main-package">
    <a href="{work['affiliate_url']}" target="_blank" rel="noopener">
      <img src="{work['image_url']}" alt="{work['title']}">
    </a>
  </div>

  <div class="specs-card">
    <div class="specs-title">📋 作品基本スペック＆キャスト情報</div>
    <table class="specs-table">
      <tr><th>主演女優</th><td><b>{work['actress']}</b></td></tr>
      <tr><th>メーカー</th><td>{work['maker']}</td></tr>
      <tr><th>レーベル</th><td>{work['label']}</td></tr>
      <tr><th>シリーズ</th><td>{work['series']}</td></tr>
      <tr><th>監督</th><td>{work.get('director', '非公開')}</td></tr>
      <tr><th>配信開始</th><td>{work['date']}</td></tr>
      <tr><th>評価</th><td>⭐ {work.get('rating', '4.5')} ({work.get('review_count', '多数')}件)</td></tr>
      <tr><th>目安価格</th><td style="color: #dc2626; font-weight: bold;">{work['price']}</td></tr>
    </table>
  </div>

  <div class="section-title">🌟 作品のプロローグ＆注目理由</div>
  <div class="section-body">
    {clean_prose_to_html(review.get('intro', ''))}
  </div>

  <div class="section-title">📖 あらすじ・シチュエーション設定の妙</div>
  <div class="section-body">
    {clean_prose_to_html(review.get('story', ''))}
  </div>

  <div class="section-title">🎭 主演キャスト魅力の徹底分析</div>
  <div class="section-body">
    {clean_prose_to_html(review.get('cast_analysis', ''))}
  </div>

  <div class="section-title">💡 編集部が唸った！注目ポイント徹底解説</div>
  <div style="margin-bottom: 25px;">
    {highlights_html}
  </div>

  <div class="section-title">🎥 演出・カメラワーク＆編集リズム分析</div>
  <div class="section-body">
    {clean_prose_to_html(review.get('direction_analysis', ''))}
  </div>

  <div class="section-title">📸 名場面サンプルシーンギャラリー</div>
  {sample_html}

  <div class="sr-score-card">
    <div class="sr-score-title">📊 編集部 5項目総合スコア</div>
    <div class="sr-score-grid">
      {score_grid_html}
    </div>
  </div>

  <div class="rec-box">
    <div style="font-size: 16px; font-weight: bold; color: #86198f;">🎯 こんな方におすすめ！</div>
    <ul>
      {rec_html}
    </ul>
  </div>

  <div class="caveat-box">
    <div style="font-size: 15.5px; font-weight: bold; color: #c2410c;">⚖️ 視聴前の注意点（正直な評価）</div>
    <ul>
      {not_rec_html}
    </ul>
  </div>

  <div class="section-title">❓ 視聴前によくある質問 Q&amp;A</div>
  <div style="margin-bottom: 25px;">
    {qa_html}
  </div>

  <div class="section-title">🏁 総評・まとめ</div>
  <div class="section-body">
    {clean_prose_to_html(review.get('conclusion', ''))}
  </div>

  <div class="cta-banner">
    <h3 style="margin: 0 0 10px; font-size: 20px;">🎬 {work['actress']}さんの熱演をフル映像で体感！</h3>
    <p style="margin: 0 0 10px; font-size: 14px; opacity: 0.9;">公式サイトでは無料サンプル動画やユーザーレビューも多数公開されています。</p>
    <a href="{work['affiliate_url']}" class="btn-primary" target="_blank" rel="noopener">
      👉 作品の詳細・サンプル動画を見る (公式サイト)
    </a>
  </div>

</div>
"""
        html_out += build_monetize_section(subject=work.get("actress"), mode="review")
        return title, html_out, category, final_tags

    def post_single_review(self, keyword=None, dry_run=False, publish=True, discard_draft=False, max_parts_per_run=None):
        """3パート分割生成（途中中断時は下書き保存・次回再開）→完成時のみ画像アップロード・投稿・履歴更新を行う"""
        original_draft_file = self.draft_file
        if dry_run and os.path.abspath(self.draft_file) == os.path.abspath(DRAFT_FILE):
            os.makedirs("scratch", exist_ok=True)
            self.draft_file = os.path.join(os.path.dirname(__file__), "scratch", "single_review_draft_dryrun.json")

        try:
            status, payload = self.generate_or_resume_draft(
                keyword=keyword,
                dry_run=dry_run,
                discard_draft=discard_draft,
                max_parts_per_run=max_parts_per_run,
            )
            if status == "DEFERRED_DRAFT":
                return None, "DEFERRED_DRAFT"
            if status != "COMPLETE":
                return None, None

            work = payload["work"]
            review = payload["review"]

            if not dry_run and work.get("image_url"):
                uploaded_img = self.upload_image(work["image_url"])
                if uploaded_img:
                    work["image_url"] = uploaded_img

            title, html_content, category, tags = self.generate_review_article_html(work, review)

            if dry_run:
                print(f"[DRY-RUN] タイトル ({len(title.encode('utf-8'))} bytes): {title}")
                print(f"[DRY-RUN] カテゴリー: {category}")
                print(f"[DRY-RUN] タグ: {tags}")
                print(f"[DRY-RUN] HTML文字数: {len(html_content)}")
                os.makedirs("scratch", exist_ok=True)
                with open("scratch/single_review_preview.html", "w", encoding="utf-8") as f:
                    f.write(html_content)
                self._clear_draft()
                print("プレビューを scratch/single_review_preview.html に保存しました。")
                return title, html_content

            endpoint = f"https://livedoor.blogcms.jp/atompub/{self.blog_id}/article"
            safe_title = truncate_utf8_bytes(title, max_bytes=240, suffix="…")
            escaped_title = saxutils.escape(safe_title)

            category_tags = ""
            seen_tags = set()
            for tag in [category] + tags[:10]:
                tstr = str(tag).strip()
                if tstr and tstr not in seen_tags:
                    seen_tags.add(tstr)
                    category_tags += f'<category term="{saxutils.escape(tstr)}" />\n'

            draft_val = "no" if publish else "yes"
            xml_payload = f'''<?xml version="1.0" encoding="utf-8"?>
<entry xmlns="http://www.w3.org/2005/Atom"
       xmlns:app="http://www.w3.org/2007/app">
  <title>{escaped_title}</title>
  <content type="text/html">
    <![CDATA[{html_content}]]>
  </content>
  {category_tags}
  <app:control>
    <app:draft>{draft_val}</app:draft>
  </app:control>
</entry>'''

            print(f"ライブドアブログ ({self.blog_id}) へ単体深掘りレビューを投稿中... [{safe_title}]")
            response = requests.post(
                endpoint,
                auth=HTTPBasicAuth(self.livedoor_id, self.api_key),
                data=xml_payload.encode("utf-8"),
                headers={"Content-Type": "application/atom+xml;type=entry"},
                timeout=25,
            )

            if response.status_code in [200, 201]:
                print(f"[SUCCESS] 単体深掘りレビューの投稿に成功しました！(ステータス: {response.status_code})")
                art_url = ""
                try:
                    import xml.etree.ElementTree as ET
                    root = ET.fromstring(response.text)
                    ns = {"atom": "http://www.w3.org/2005/Atom"}
                    alt_links = [l.attrib.get("href") for l in root.findall("atom:link", ns) if l.attrib.get("rel") == "alternate"]
                    if alt_links:
                        art_url = alt_links[0]
                except Exception as e:
                    print(f"[URL抽出警告] {e}")

                if not art_url:
                    art_url = f"https://{self.blog_id}.livedoor.blog/"

                print(f"[公開URL] {art_url}")

                try:
                    hist = self._load_history()
                    hist.append(
                        {
                            "cid": work.get("content_id", ""),
                            "actress": work.get("actress", ""),
                            "title": safe_title,
                            "url": art_url,
                            "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        }
                    )
                    self._save_history(hist)
                    print(f"[履歴更新] {self.history_file} に投稿履歴を記録しました。")
                except Exception as e:
                    print(f"[履歴保存エラー] {e}")

                self._clear_draft()

                if publish:
                    try:
                        from notifier import ArticleNotifier
                        notifier = ArticleNotifier()
                        blog_name = "大人の性教育" if "ranking000" in self.blog_id else None
                        n_tags = [category, "大人の性教育"]
                        if work.get("actress"):
                            n_tags.append(work.get("actress"))
                        notifier.send_notification_email(
                            title=safe_title,
                            article_url=art_url,
                            category=category,
                            blog_title=blog_name,
                            hashtags=n_tags,
                        )
                    except Exception as notify_err:
                        print(f"[通知処理エラー] {notify_err}")

                return safe_title, response.text
            else:
                print(f"[FAILED] 投稿失敗: ステータス {response.status_code}（下書きファイルは次回リトライのため保持します）")
                print(response.text)
                raise RuntimeError(f"ライブドアブログ投稿失敗: {response.status_code} - {response.text}")
        finally:
            self.draft_file = original_draft_file

    def update_existing_article(self, article_id, new_title, new_html, category="特選レビュー", tags=None):
        """既存記事をAtomPub PUTで上書きリライト更新する"""
        endpoint = f"https://livedoor.blogcms.jp/atompub/{self.blog_id}/article/{article_id}"
        safe_title = truncate_utf8_bytes(new_title, max_bytes=240, suffix="…")
        escaped_title = saxutils.escape(safe_title)

        category_tags = ""
        tag_list = [category] + (tags if tags else [])
        for tag in tag_list[:10]:
            category_tags += f'<category term="{saxutils.escape(tag)}" />\n'

        xml_payload = f'''<?xml version="1.0" encoding="utf-8"?>
<entry xmlns="http://www.w3.org/2005/Atom"
       xmlns:app="http://www.w3.org/2007/app">
  <title>{escaped_title}</title>
  <content type="text/html">
    <![CDATA[{new_html}]]>
  </content>
  {category_tags}
</entry>'''

        print(f"記事ID {article_id} をリライト更新中... [{safe_title}]")
        response = requests.put(
            endpoint,
            auth=HTTPBasicAuth(self.livedoor_id, self.api_key),
            data=xml_payload.encode("utf-8"),
            headers={"Content-Type": "application/atom+xml;type=entry"},
            timeout=25,
        )

        if response.status_code in [200, 201]:
            print(f"[SUCCESS] 記事ID {article_id} のリニューアル更新に成功しました！")
            return True
        else:
            print(f"[FAILED] 更新失敗: ステータス {response.status_code}")
            print(response.text)
            return False


if __name__ == "__main__":
    import argparse
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description="1作品深掘りレビュー記事生成スクリプト")
    parser.add_argument("--keyword", type=str, default=None, help="検索キーワード")
    parser.add_argument("--dry-run", action="store_true", help="投稿せずHTML生成のみテストする")
    parser.add_argument("--draft", action="store_true", help="公開せず下書き保存する")
    parser.add_argument("--discard-draft", action="store_true", help="保存済みの未完了下書きを破棄して新規作成")
    parser.add_argument("--max-parts-per-run", type=int, default=None, help="1回の実行で生成する最大パート数（テスト・分割用）")
    parser.add_argument("--blog-id", type=str, default="ranking000", help="対象ブログID")
    args = parser.parse_args()

    try:
        engine = SingleReviewEngine(blog_id=args.blog_id)
        engine.post_single_review(
            keyword=args.keyword,
            dry_run=args.dry_run,
            publish=not args.draft,
            discard_draft=args.discard_draft,
            max_parts_per_run=args.max_parts_per_run,
        )
    except Exception as e:
        print(f"[実行エラー] {e}")
        sys.exit(1)
