import json
import os
import re
import time
import requests

GEMINI_CANDIDATE_MODELS = [
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
]

GEMINI_SAFETY_SETTINGS = [
    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
]

BLOCKED_FINISH_REASONS = {
    "SAFETY",
    "PROHIBITED_CONTENT",
    "RECITATION",
    "BLOCKLIST",
    "SPII",
}


def call_gemini_rest(
    api_key,
    prompt,
    max_output_tokens=16384,
    temperature=0.75,
    timeout=75,
    candidate_models=None,
):
    """
    Gemini REST APIを呼び出し、本文・finishReason・モデル名・usageMetadataを返す。
    複数モデルフォールバック・指数バックオフ・安全性設定対応。
    """
    if not api_key:
        raise ValueError("GEMINI_API_KEY環境変数が設定されていません。")

    models = candidate_models or GEMINI_CANDIDATE_MODELS
    headers = {"Content-Type": "application/json"}
    last_err = None

    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        attempt = 0
        while attempt < 2:
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_output_tokens,
                },
                "safetySettings": GEMINI_SAFETY_SETTINGS,
            }
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates") or []
                    if not candidates:
                        fb = data.get("promptFeedback", {})
                        print(f"モデル {model} 候補なし (promptFeedback={fb})。次モデルへ...", flush=True)
                        last_err = f"Empty candidates on {model}: {fb}"
                        break

                    candidate = candidates[0]
                    finish_reason = candidate.get("finishReason", "UNKNOWN")
                    parts = candidate.get("content", {}).get("parts") or []
                    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))

                    if finish_reason in BLOCKED_FINISH_REASONS or not text.strip():
                        print(f"モデル {model} 出力ブロック/空 (finishReason={finish_reason})。次モデルへ...", flush=True)
                        last_err = f"{model} finishReason={finish_reason}"
                        break

                    if finish_reason in ("STOP", "MAX_TOKENS"):
                        return {
                            "text": text,
                            "finish_reason": finish_reason,
                            "model": model,
                            "usage": data.get("usageMetadata", {}),
                        }

                    print(f"モデル {model} 想定外のfinishReason={finish_reason}。次モデルへ...", flush=True)
                    last_err = f"{model} unexpected finishReason={finish_reason}"
                    break

                elif resp.status_code in (429, 503):
                    wait_sec = (attempt + 1) * 3
                    print(f"モデル {model} 混雑中({resp.status_code})。{wait_sec}秒待機して再試行...", flush=True)
                    time.sleep(wait_sec)
                    attempt += 1
                    continue

                else:
                    last_err = f"{model} {resp.status_code}: {resp.text[:400]}"
                    print(f"モデル {model} エラー ({resp.status_code})。次モデルへ...", flush=True)
                    break

            except requests.exceptions.Timeout:
                print(f"モデル {model} タイムアウト。次のモデルへ...", flush=True)
                last_err = f"{model} request timed out"
                break
            except Exception as e:
                last_err = f"{model} {e}"
                print(f"モデル {model} 例外: {e}", flush=True)
                time.sleep(2)
                attempt += 1

    raise RuntimeError(f"Gemini APIの全候補モデルでの呼び出しに失敗しました: {last_err}")


def extract_json_dict(raw_text):
    """コードフェンス等を含むテキストから最外のJSONオブジェクトを抽出・パースする"""
    if not raw_text or not str(raw_text).strip():
        raise ValueError("JSON抽出対象が空です")
    cleaned = str(raw_text).strip()
    cleaned = re.sub(r"^```(?:json|JSON)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("JSONオブジェクトが見つかりません")

    snippet = cleaned[start : end + 1]
    parsed = json.loads(snippet)
    if not isinstance(parsed, dict):
        raise ValueError("パース結果がJSONオブジェクト(dict)ではありません")
    return parsed


def plain_text_len(text):
    """HTMLタグと空白を除いた実文字数を返す"""
    if text is None:
        return 0
    s = str(text)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\s+", "", s)
    return len(s)


def _convert_markdown_bold_outside_tags(text):
    parts = re.split(r"(<[^>]+>)", text)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"\*\*([^\*\n]+?)\*\*", r"<strong>\1</strong>", parts[i])
    return "".join(parts)


def clean_prose_to_html(text):
    """プレーンテキスト／簡易HTMLの長文を段落整形し、不要なMarkdown記法をHTML化する"""
    if not text:
        return ""
    s = str(text).strip()
    s = re.sub(r"^```(?:html|HTML)?\s*", "", s)
    s = re.sub(r"\s*```$", "", s).strip()
    s = _convert_markdown_bold_outside_tags(s)

    # すでにブロックHTMLタグで構造化されている場合は段落分割しすぎない
    if re.search(r"<(?:p|div|ul|ol|h[1-6]|section)\b", s, flags=re.IGNORECASE):
        return s

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", s) if p.strip()]
    if not paragraphs:
        return ""
    rendered = []
    for p in paragraphs:
        p_html = p.replace("\n", "<br>")
        rendered.append(f'<p style="margin:0 0 14px 0;">{p_html}</p>')
    return "\n".join(rendered)


def truncate_utf8_bytes(text, max_bytes=240, suffix="…"):
    """UTF-8バイト長が max_bytes を超えないよう文字単位で安全に短縮する"""
    if text is None:
        return ""
    s = str(text)
    if len(s.encode("utf-8")) <= max_bytes:
        return s
    suffix_bytes = len(suffix.encode("utf-8"))
    limit = max(0, max_bytes - suffix_bytes)
    out = s
    while out and len(out.encode("utf-8")) > limit:
        out = out[:-1]
    return out + suffix


def load_json_safe(path, default=None):
    """JSONファイルを安全に読み込む（存在しない・破損時は default を返す）"""
    if not path or not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"[JSON読み込みエラー: {path}] {e}")
        return default


def save_json_atomic(path, data):
    """一時ファイル経由でJSONをアトミックに保存する"""
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = path + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)
    except Exception as e:
        print(f"[JSON保存エラー: {path}] {e}")
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise
