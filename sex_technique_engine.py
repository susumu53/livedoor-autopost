import os
import re
import json
import random
import datetime
import argparse
import time
import requests
import subprocess
import sys
from dotenv import load_dotenv

from livedoor_client import LivedoorClient
from dmm_client import DMMClient
from curation_engine import sanitize_text
from monetize_helper import build_monetize_section, get_amazon_url

load_dotenv()

# ========================================================
# 7大カテゴリー＆厳選・充実トピックデータベース (pan-pan.co準拠)
# ========================================================
CATEGORIES = {
    "all": {
        "name": "セックステクニック",
        "display_name": "SEX大全",
        "icon": "💋",
        "desc": "総合ガイド、セックスの基本原則、マンネリ打破、満足度を高める心得",
        "topics": [
            {
                "id": "all_01",
                "title": "【完全保存版】女性を確実にイカせるセックスの黄金ロードマップ！前戯からピストン、事後ケアまで徹底網羅",
                "keyword": "セックス やり方 コツ 満足度",
                "summary": "女性の快感スイッチを順序正しく入れる全体設計図。時間配分、雰囲気作り、愛撫と挿入の連動ステップを全解剖。"
            },
            {
                "id": "all_02",
                "title": "セックスのマンネリを完全打破する5つの秘策！いつもと違う刺激でお互いの興奮を再燃させる方法",
                "keyword": "マンネリ セックス 刺激 変化",
                "summary": "付き合いが長くなったカップルのための劇的リフレッシュ術。照明・シチュエーション・普段使わない体位の導入。"
            },
            {
                "id": "all_03",
                "title": "女性が「また抱かれたい」と本能で感じる男の共通点！技術以上に重要な安心感とリズムの正体",
                "keyword": "セックス 男 魅力 満足度",
                "summary": "テクニックだけでは満たされない女性心理の深層。呼吸の合わせ方、包容力、求められていると感じさせる仕草。"
            },
            {
                "id": "all_04",
                "title": "AVの真似は今すぐやめろ！女性が本音で嫌がる「勘違いセックス」と本当に求めている触れ合い",
                "keyword": "AV 勘違い セックス 本音 女性心理",
                "summary": "激しいピストンや強引な挿入がNGな解剖学的理由。映画やAVの演出と現実の身体の違いを徹底レクチャー。"
            },
            {
                "id": "all_05",
                "title": "長時間のセックスでも疲れ知らず！男性の体力温存術と女性を焦らして限界まで高める時間術",
                "keyword": "セックス 長時間 体力 焦らし",
                "summary": "腰や膝への負担を軽減するポジショニングと、ピストンを止めても快感が続くグラインド＆フェザータッチの併用術。"
            }
        ]
    },
    "foreplay": {
        "name": "前戯・愛撫",
        "display_name": "前戯・愛撫",
        "icon": "💖",
        "desc": "キス、手マン、焦らし、雰囲気作り、スキンシップ",
        "topics": [
            {
                "id": "fp_01",
                "title": "【前戯の教科書】女性が濡れまくる愛撫の黄金ルート！焦らしとフェザータッチの極意",
                "keyword": "前戯 愛撫 フェザータッチ 焦らし",
                "summary": "服の上からのアプローチから始まり、直接触れるまでのテンポとタッチの強弱を徹底解説。女性がもっと触れてほしくなる愛撫の順序とは。"
            },
            {
                "id": "fp_02",
                "title": "手マンで必ず悦ばせる指使いの正解！回転・ストロークと愛液を促すテンポ",
                "keyword": "手マン 指使い 愛撫 コツ",
                "summary": "爪の処理から挿入角度、女性の呼吸に合わせたスピードの緩急。決して痛がらせず快感を積み上げるテクニック。"
            },
            {
                "id": "fp_03",
                "title": "彼女をとろけさせるキステクニック！ディープキスと唇・首筋の攻め方",
                "keyword": "キス ディープキス 前戯 首筋",
                "summary": "キスのタイミング、唇の合わせ方、舌の絡ませ方、耳元や首筋への移行テクニックでスイッチを入れる方法。"
            },
            {
                "id": "fp_04",
                "title": "焦らし愛撫で感度を極限まで高める！触れそうで触れない寸止めアプローチ",
                "keyword": "焦らし 感度 寸止め 愛撫",
                "summary": "直接的な性感帯をあえて避けて周囲をなぞることで、女性の興奮と期待感をMAXまで引き上げる焦らしの技術。"
            },
            {
                "id": "fp_05",
                "title": "服を脱がせる瞬間から前戯は始まっている！女性をドキドキさせる脱がせ方とムード演出",
                "keyword": "脱がせ方 ムード 前戯 スキンシップ",
                "summary": "急いで脱がせるのは野暮。目線と指先のタッチを意識して、相手の恥じらいを心地よい快感に変える脱がせ方。"
            },
            {
                "id": "fp_06",
                "title": "胸・バスト愛撫の正しい順序！いきなり乳首をつままない大人のタッチテクニック",
                "keyword": "胸 愛撫 バスト 乳首 触り方",
                "summary": "外側から包み込むように温め、手のひら全体の密着から指先へのグラデーション。痛がらせずに声を漏らさせるアプローチ。"
            }
        ]
    },
    "positions": {
        "name": "体位・挿入",
        "display_name": "体位・挿入",
        "icon": "🔥",
        "desc": "寝バック、正常位、騎乗位、側位、角度と動かし方",
        "topics": [
            {
                "id": "pos_01",
                "title": "寝バックセックスの正解はこれ！疲れない＆お互いが最高に気持ちいい角度の作り方",
                "keyword": "寝バック バック 体位 角度",
                "summary": "抜けやすさ・入れづらさを解消するクッション活用法と、女性の腰の反らせ方、男性が疲れずに深く突けるポジショニング。"
            },
            {
                "id": "pos_02",
                "title": "正常位で深い快感を与える腰のグラインド術！ピストンだけに頼らない秘訣",
                "keyword": "正常位 体位 グラインド 密着",
                "summary": "単なる前後運動ではなく、恥骨の密着と円を描くような腰の動きでクリトリスとGスポットを同時に刺激する高等テク。"
            },
            {
                "id": "pos_03",
                "title": "側位（スプーンポジション）の破壊力！密着度MAXで長時間愛し合える極上体位",
                "keyword": "側位 スプーン 体位 密着",
                "summary": "後ろから優しく抱きしめながら愛撫と挿入を同時に味わう。リラックスした状態でお互いの体温を感じる大人の体位。"
            },
            {
                "id": "pos_04",
                "title": "騎乗位で男性を虜にする！女性が主導権を握りつつイキまくる体勢と動かし方",
                "keyword": "騎乗位 体位 コツ 快感",
                "summary": "上下運動だけじゃない前後のスライド運動。男性の胸元に手を置きながら視線と声で圧倒的に盛り上げるコツ。"
            },
            {
                "id": "pos_05",
                "title": "対面座位で深まる愛と快感！キスとハグを交わしながら奥深くまで響かせるテクニック",
                "keyword": "対面座位 体位 密着 キス",
                "summary": "目と目を合わせながらの最深密着。男性の腿の上に座らせ、最小限の腰の揺らしで子宮頸部へ届かせる極上の体位。"
            },
            {
                "id": "pos_06",
                "title": "屈曲位でGスポットを直撃！クッションで腰を浮かせるだけで劇的に変わる挿入角度",
                "keyword": "屈曲位 体位 Gスポット 挿入角度",
                "summary": "女性の脚を抱え込むように持ち上げる角度の作り方。浅く入れただけで奥壁を擦り上げる驚異のヒット率向上法。"
            }
        ]
    },
    "zones": {
        "name": "性感帯・潮吹き",
        "display_name": "性感帯・潮吹き",
        "icon": "🌊",
        "desc": "Gスポット、クリトリス、ポルチオ、潮吹き開発、性感帯の見つけ方",
        "topics": [
            {
                "id": "zn_01",
                "title": "Gスポットの正確な見つけ方と刺激法！手マンで奥を触るたった1つのコツ",
                "keyword": "Gスポット 見つけ方 手マン 性感帯",
                "summary": "腟内前壁3〜5cmにあるザラザラしたスポットの見つけ方。「おいで」の手招きストロークで女性が声を漏らす刺激法。"
            },
            {
                "id": "zn_02",
                "title": "潮吹きのメカニズムと実践ガイド！初心者でも失敗しない水分補給と脱力アプローチ",
                "keyword": "潮吹き やり方 メカニズム スキーン腺",
                "summary": "スキーン腺と膀胱周辺の仕組みを科学的に理解。尿意と快感の違い、事前の水分補給とリラックス空間の作り方。"
            },
            {
                "id": "zn_03",
                "title": "ポルチオ開発の真実！子宮口への優しい刺激で未体験の快感へ導くステップ",
                "keyword": "ポルチオ 子宮口 性感帯 開発",
                "summary": "痛がりやすい部位だからこその細心の注意。しっかり濡れて子宮が降りてきたタイミングでのタッチ方法。"
            },
            {
                "id": "zn_04",
                "title": "クリトリスの構造を解剖学的に理解する！表面だけじゃない「陰核脚」まで響かせる面刺激",
                "keyword": "クリトリス 性感帯 構造 刺激法",
                "summary": "見えている部分は氷山の一角。包皮の摩擦を防ぎ、周りのふくらみごと優しく圧迫して奥まで響かせる刺激の真髄。"
            },
            {
                "id": "zn_05",
                "title": "隠れた性感帯「うなじ・耳裏・背筋」の開発法！ゾクゾクする鳥肌快感を引き出すタッチ術",
                "keyword": "隠れ性感帯 耳元 うなじ 背中",
                "summary": "性器だけに集中しない全身の性感帯マッピング。吐息とリップタッチで自律神経を緩め、感度を底上げする手法。"
            }
        ]
    },
    "oral": {
        "name": "オーラル・口技",
        "display_name": "オーラル・口技",
        "icon": "👄",
        "desc": "クンニ、フェラチオ、69、玉舐め、焦らし",
        "topics": [
            {
                "id": "or_01",
                "title": "女性が腰を浮かせて悶絶するクンニの舌技！クリトリスを直接こすらない包み込みテクニック",
                "keyword": "クンニ オーラル 舌使い コツ",
                "summary": "直接擦るのはNG！包皮越しや周辺から優しく温め、平らな舌面で面刺激するプロ直伝のオーラルテクニック。"
            },
            {
                "id": "or_02",
                "title": "彼氏がメロメロになるフェラチオの基本と応用！喉を使わず手と唇で魅了するワザ",
                "keyword": "フェラ フェラチオ オーラル 唇",
                "summary": "歯を当てない巻き込みリップ、手との連動ストローク、先端への吸い付きとバキュームで男性を骨抜きにする方法。"
            },
            {
                "id": "or_03",
                "title": "玉舐め・睾丸マッサージで快感をブースト！男性が喜ぶ優しさと力加減",
                "keyword": "金玉 睾丸 マッサージ オーラル",
                "summary": "デリケートゾーンだからこそ丁寧な愛撫が効く。温かい息を吹きかけながら優しく手のひらで転がす極上アプローチ。"
            },
            {
                "id": "or_04",
                "title": "クンニでイカせるための呼吸法とスタミナ維持！アゴが疲れないフォームと緩急のつけ方",
                "keyword": "クンニ 長時間 舌 テクニック",
                "summary": "舌先だけで頑張らない、首や上半身を使ったリズム作り。女性が呼吸を乱す瞬間に合わせてテンポを同期させる技術。"
            },
            {
                "id": "or_05",
                "title": "69（シックスナイン）をスマートに楽しむポジショニング！体勢の負担をなくす秘訣",
                "keyword": "69 シックスナイン 体位 オーラル",
                "summary": "お互いの息苦しさや首の痛みを解消する横向き69のすすめ。片方が集中しすぎて冷めないためのコミュニケーション。"
            }
        ]
    },
    "mind": {
        "name": "心理・ベッド会話",
        "display_name": "心理・会話",
        "icon": "💬",
        "desc": "言葉責め、褒め言葉、ピロートーク、事後ケア、NG行為",
        "topics": [
            {
                "id": "mi_01",
                "title": "ベッドの中で女性がキュンとする言葉責め！本音を引き出しムードを最高潮にする褒め方",
                "keyword": "言葉責め ベッド ピロートーク 心理",
                "summary": "「可愛い」「気持ちいい？」のスマートな言い方。女性が安心し解放的になれる耳元でのささやき術。"
            },
            {
                "id": "mi_02",
                "title": "セックス後のアフターケアで愛され度が3倍になる！ピロートークとスキンシップの黄金ルール",
                "keyword": "事後 アフターケア ピロートーク スキンシップ",
                "summary": "行為直後に背を向けて寝るのは厳禁！ティッシュの差し出し方、抱きしめながらの感想戦で親密さを深める方法。"
            },
            {
                "id": "mi_03",
                "title": "実は女性が冷めているNGセックス行為5選！知らずにやってしまっている地雷を回避せよ",
                "keyword": "NG行為 セックス 失敗 女性の本音",
                "summary": "強引な挿入、無言のピストン、AVの見過ぎによる勘違いなど、男が良かれと思ってやりがちな失敗を徹底解剖。"
            },
            {
                "id": "mi_04",
                "title": "パートナーの本音や好みを自然に聞き出す「ベッド外」のコミュニケーション術",
                "keyword": "セックス 相談 本音 好み コミュニケーション",
                "summary": "行為の最中には言えない要望やコンプレックスを、お風呂上がりやお酒を飲みながら優しく引き出す会話の切り出し方。"
            },
            {
                "id": "mi_05",
                "title": "羞恥心を快感に変える魔法の言葉！女性が恥ずかしさを脱ぎ捨てて乱れるきっかけの作り方",
                "keyword": "羞恥心 言葉責め 心理 興奮",
                "summary": "「恥ずかしい？」と共感してから優しく肯定する。女性の防衛本能を解きほぐし、快感に没頭させる心理学的誘導。"
            }
        ]
    },
    "goods": {
        "name": "グッズ・サポート",
        "display_name": "グッズ",
        "icon": "🎁",
        "desc": "ローション、トイ・バイブ、コンドーム、サポートクッション",
        "topics": [
            {
                "id": "gd_01",
                "title": "快感が倍増するローションの正しい使い方！冷たさを感じさせない人肌温めテクと適量",
                "keyword": "ローション 使い方 潤滑ゼリー 温め",
                "summary": "直付けは冷たくてテンションが下がる！手で温めてから優しく馴染ませる方法や、水溶性・シリコン系の賢い使い分け。"
            },
            {
                "id": "gd_02",
                "title": "カップルで楽しむ大人のおもちゃ入門！ローター＆吸引バイブを取り入れてマンネリ打破",
                "keyword": "大人のおもちゃ バイブ ローター カップル",
                "summary": "男性が嫉妬せず一緒に楽しめるトイの提案方法。前戯のアクセントとして2人で盛り上がるステップ。"
            },
            {
                "id": "gd_03",
                "title": "コンドームの選び方で感度はここまで変わる！薄さ・素材・潤滑ゼリーの違いを徹底比較",
                "keyword": "コンドーム 選び方 001 002 感度",
                "summary": "ポリウレタン製とラテックス製の特徴、熱伝導性の重要性。パートナーの痛みを防ぎお互いの生感を最大化する選択眼。"
            },
            {
                "id": "gd_04",
                "title": "セックス専用クッション（ウェッジピロー）の凄さ！腰の負担激減＆理想の挿入角度を自動キープ",
                "keyword": "サポートクッション ウェッジピロー 体位サポート 疲れない",
                "summary": "普通の枕とは違う硬さと傾斜角。正常位・寝バックでのフィット感が劇的に上がり長時間の愛撫が可能になる名脇役。"
            },
            {
                "id": "gd_05",
                "title": "温感ローション・マッサージジェルの官能世界！じんわり温かいタッチで身体を芯から緩める",
                "keyword": "温感ローション ホットローション マッサージ 快感",
                "summary": "冷え性の女性に抜群の効果を発揮する温感アイテム。息を吹きかけるとさらに熱を帯びるギミックを活かした愛撫法。"
            }
        ]
    }
}

HISTORY_FILE = os.path.join(os.path.dirname(__file__), "sex_tech_history.json")
DRAFT_FILE = os.path.join(os.path.dirname(__file__), "sex_tech_draft.json")

ARTICLE_ANGLES = [
    {
        "key": "beginner_basics",
        "name": "初心者・基礎完全ガイド",
        "desc": "初めて試す人でも失敗せず安心して実践できるよう、準備・基本フォーム・最初の一歩を丁寧に噛み砕いて解説する切り口",
    },
    {
        "key": "long_term_couple",
        "name": "マンネリ打破・交際歴が長いカップル／夫婦編",
        "desc": "慣れや作業感を解消し、長年連れ添った2人に新鮮なドキドキと余韻を取り戻すための工夫や雰囲気づくりに特化した切り口",
    },
    {
        "key": "female_perspective",
        "name": "女性目線の本音・心理深掘り編",
        "desc": "男性が良かれと思ってやりがちな行動と女性が本当に求めている触れ合いのギャップを、女性心理と本音の視点から解き明かす切り口",
    },
    {
        "key": "recovery_troubleshoot",
        "name": "失敗からのリカバリー＆苦手克服特化編",
        "desc": "「痛がられた」「反応が薄い」「空気が止まった」といった失敗場面から立て直す具体的手順と原因別の修正に特化した切り口",
    },
    {
        "key": "weekday_short_quality",
        "name": "平日夜・短時間で濃密に満たす時短テク編",
        "desc": "忙しく疲れた平日夜でも無理なく取り入れられ、短い時間で相手の満足度と親密さを引き上げる高効率アプローチに特化した切り口",
    },
    {
        "key": "deep_sensory_slow",
        "name": "スロー＆五感フル活用の濃密アプローチ編",
        "desc": "急がず温度・吐息・香り・照明・触覚のグラデーションを活かして感度をじっくり育てる、大人のスローアプローチに特化した切り口",
    },
    {
        "key": "communication_sync",
        "name": "声掛け・合図・コミュニケーション連動編",
        "desc": "無言プレイを卒業し、自然な確認・褒め言葉・呼吸や合図の共有によって相手の安心感と開放感を引き出す切り口",
    },
    {
        "key": "advanced_mastery",
        "name": "ワンランク上の応用・極めテク編",
        "desc": "基本を押さえた人向けに、緩急の設計・複数要素の組み合わせ・微細な角度調整で満足度をもう一段引き上げる応用切り口",
    },
]

ARTICLE_SECTIONS = [
    {
        "key": "intro_mechanism",
        "label": "導入・目次・基本メカニズム",
        "min_chars": 700,
        "required_h2": 1,
        "instruction": """
1. 導入リード文（`<p>` 2〜4段落）:
   - 読者のリアルな悩みや失敗（「痛がられてしまう」「反応が薄い」「マンネリ化した」など）への深い共感
   - 本記事を読むことで得られる具体的な変化とメリット
2. 目次ボックス（`<div class="st-toc">`）:
   - `<div class="st-toc-title">📖 この記事の目次</div>` と `<ol>` リスト
   - `#sec1`〜`#sec5` へのアンカーリンク（5項目すべて）
3. `<h2 id="sec1">1. （基本メカニズム・心構えに関する具体的な見出し）</h2>`:
   - なぜこのテクニックが重要なのか、解剖学的・生理学的・心理的な根拠を丁寧に解説
   - `.st-point-box`（`.st-point-title` 付き）で核心ポイントを整理
   - `.st-speech-box`（`.st-speech-avatar` + `.st-speech-bubble`）でセラピストのリアルな助言を1つ入れる
""",
    },
    {
        "key": "practice_steps",
        "label": "ステップ別・超実践テクニック",
        "min_chars": 1200,
        "required_h2": 1,
        "instruction": """
`<h2 id="sec2">2. （実践ステップに関する具体的な見出し）</h2>`:
- 4〜5個の具体的なステップを `.st-step-card` で作成（各カード内に `.st-step-badge` で `STEP 1`〜`STEP 5`、`<h3>` で見出し）
- 手・指・腰・舌などの具体的な動き方、角度、テンポ、呼吸との合わせ方、声掛けまで「今夜そのまま真似できる」レベルで詳細に描写
- 力加減やスピードの目安を 1〜10 のスケールで視覚化する `.st-scale-box` を少なくとも1〜2個入れる（`.st-scale-row` / `.st-scale-label` / `.st-scale-bar` / `.st-scale-fill` の `style="width:XX%;"`）
- 反応が劇的に変わるチェックポイントを `.st-point-box` で補足
- パートナーが安心・没頭できるプロの助言を `.st-speech-box` で1〜2個入れる
""",
    },
    {
        "key": "ng_troubleshoot",
        "label": "NG行為・反応別リカバリー＆Q&A",
        "min_chars": 900,
        "required_h2": 2,
        "instruction": """
1. `<h2 id="sec3">3. （よくあるNG行為・失敗例に関する具体的な見出し）</h2>`:
   - 3〜4個の代表的なNG行為を `.st-ng-box`（`.st-ng-title` 付き）で紹介
   - それぞれ「なぜ相手が冷める／痛くなるのか（解剖学的・心理的理由）」と「正しい回避策・言い換え／動きの修正法」を具体的に対比
2. `<h2 id="sec4">4. （反応別リカバリー＆よくある質問Q&Aに関する具体的な見出し）</h2>`:
   - 相手の反応（痛がる、恥ずかしがる、集中が切れる、なかなか達しない等）に合わせた柔軟な切り替え方
   - 実践的な Q&A を 3〜4問、`.st-qa-box`（`<div class="st-qa-q">Q. ...</div>` と `<div class="st-qa-a">A. ...</div>`）で丁寧に回答
""",
    },
    {
        "key": "summary_action",
        "label": "チェックリスト＆まとめ",
        "min_chars": 450,
        "required_h2": 1,
        "instruction": """
`<h2 id="sec5">5. （まとめ＆今夜からできるワンアクションに関する具体的な見出し）</h2>`:
- 今夜すぐ確認できる実践チェックリスト（`<ul class="st-checklist">` で5〜6項目）
- まずはこれだけ試せばOKという「今日からできるワンアクション」を `.st-point-box` で強調
- パートナーとの信頼と心地よさを大切にする、温かく前向きな結びのメッセージ（`<p>` 2〜3段落）
""",
    },
]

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


def _plain_text_length(html_text):
    """HTMLタグと空白を除いた本文の実文字数を返す"""
    if not html_text:
        return 0
    without_tags = re.sub(r"<[^>]+>", "", html_text)
    without_ws = re.sub(r"\s+", "", without_tags)
    return len(without_ws)


def _convert_markdown_bold_outside_tags(html_text):
    """HTMLタグ属性に触れずにテキストノード内の **...** のみ <strong>...</strong> に変換する"""
    parts = re.split(r"(<[^>]+>)", html_text)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"\*\*([^\*\n]+?)\*\*", r"<strong>\1</strong>", parts[i])
    return "".join(parts)


def _clean_generated_html(html_text):
    """生成HTMLからコードフェンス・不要な文書タグ・<style>ブロック・Markdown記法を除去"""
    if not html_text:
        return ""
    cleaned = html_text.strip()
    cleaned = re.sub(r"^```(?:html|HTML)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    cleaned = re.sub(r"<!DOCTYPE[^>]*>", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<head\b[^>]*>.*?</head>", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"</?(?:html|body)\b[^>]*>", "", cleaned, flags=re.IGNORECASE)
    # 閉じた <style>...</style> ブロックを丸ごと除去（未閉じは検証で弾く）
    cleaned = re.sub(r"<style\b[^>]*>.*?</style>", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = _convert_markdown_bold_outside_tags(cleaned)
    return cleaned.strip()


def _merge_continuation_html(existing_html, continuation_html):
    """途中切れHTMLと続きの生成HTMLを重複なく連結する"""
    base = existing_html or ""
    cont = _clean_generated_html(continuation_html)
    if not base:
        return cont
    if not cont:
        return base

    # 既存末尾と続き先頭に 10〜120 文字の完全一致オーバーラップがあれば除去
    max_overlap = min(120, len(base), len(cont))
    overlap_len = 0
    for n in range(max_overlap, 9, -1):
        if base.endswith(cont[:n]):
            overlap_len = n
            break

    if overlap_len > 0:
        cont = cont[overlap_len:]
    else:
        # 改行や空白の違いで重なるケースを緩やかにチェック
        base_r = base.rstrip()
        cont_l = cont.lstrip()
        max_overlap_s = min(120, len(base_r), len(cont_l))
        for n in range(max_overlap_s, 9, -1):
            if base_r.endswith(cont_l[:n]):
                cont = cont_l[n:]
                base = base_r
                break

    return base + cont


def _has_mid_tag_truncation(html_text):
    """末尾が閉じ括弧なしのタグ途中で切れているか判定"""
    last_open = html_text.rfind("<")
    last_close = html_text.rfind(">")
    return last_open > last_close


def _check_balanced_tags(html_text, tag_names=("div", "section")):
    """指定タグの開閉バランスを検証する"""
    for tag in tag_names:
        open_count = len(re.findall(rf"<{tag}\b", html_text, flags=re.IGNORECASE))
        close_count = len(re.findall(rf"</{tag}\s*>", html_text, flags=re.IGNORECASE))
        if open_count != close_count:
            return False, f"<{tag}>タグの開閉数が不一致 (open={open_count}, close={close_count})"
    return True, "OK"


def _validate_section_html(html_text, section_spec):
    """セクション単位のHTML完全性チェック。(is_valid, reason) を返す"""
    if not html_text or not html_text.strip():
        return False, "生成結果が空です"
    if re.search(r"<style\b", html_text, flags=re.IGNORECASE):
        return False, "未閉じの<style>タグが含まれています"
    if _has_mid_tag_truncation(html_text):
        return False, "HTMLタグの途中で切断されています"

    plain_len = _plain_text_length(html_text)
    min_chars = section_spec.get("min_chars", 400)
    if plain_len < min_chars:
        return False, f"本文文字数が不足しています ({plain_len} < {min_chars})"

    h2_count = len(re.findall(r"<h2\b", html_text, flags=re.IGNORECASE))
    req_h2 = section_spec.get("required_h2", 1)
    if h2_count < req_h2:
        return False, f"<h2>見出し数が不足しています ({h2_count} < {req_h2})"

    balanced, bal_msg = _check_balanced_tags(html_text, ("div", "section"))
    if not balanced:
        return False, bal_msg

    return True, "OK"


def _validate_full_article_html(combined_body):
    """記事全体のHTML完全性チェック。(is_valid, reason) を返す"""
    if not combined_body or not combined_body.strip():
        return False, "記事本文が空です"
    if re.search(r"<style\b", combined_body, flags=re.IGNORECASE):
        return False, "未閉じの<style>タグが含まれています"
    if _has_mid_tag_truncation(combined_body):
        return False, "HTMLタグの途中で切断されています"

    plain_len = _plain_text_length(combined_body)
    if plain_len < 3000:
        return False, f"記事全体の文字数が不足しています ({plain_len} < 3000)"

    h2_count = len(re.findall(r"<h2\b", combined_body, flags=re.IGNORECASE))
    if h2_count < 4:
        return False, f"記事全体の<h2>見出し数が不足しています ({h2_count} < 4)"

    balanced, bal_msg = _check_balanced_tags(combined_body, ("div", "section"))
    if not balanced:
        return False, bal_msg

    return True, "OK"


def _extract_h2_titles(html_text):
    """HTMLから<h2>見出しテキスト一覧を抽出"""
    raw = re.findall(r"<h2[^>]*>(.*?)</h2>", html_text or "", flags=re.IGNORECASE | re.DOTALL)
    return [re.sub(r"<[^>]+>", "", h).strip() for h in raw if re.sub(r"<[^>]+>", "", h).strip()]


class SexTechniqueEngine:
    def __init__(self, blog_id="ranking000", draft_file=None):
        self.blog_id = blog_id or os.getenv("LIVEDOOR_BLOG_ID", "ranking000")
        self.livedoor = LivedoorClient(blog_id=self.blog_id)
        self.dmm = DMMClient()
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        self.draft_file = draft_file or DRAFT_FILE
        self.history = self._load_history()

    def _load_history(self):
        """投稿済みトピック履歴の読み込み"""
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                print(f"[履歴読み込みエラー] {e}")
        return {"posted_topics": [], "last_category": None}

    def _save_history(self):
        """投稿済みトピック履歴の保存"""
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(self.history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[履歴保存エラー] {e}")

    def _load_draft(self):
        """途中保存された下書きデータの読み込み"""
        if not os.path.exists(self.draft_file):
            return None
        try:
            with open(self.draft_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except Exception as e:
            print(f"[下書き読み込みエラー] {e}")
        return None

    def _save_draft(self, draft):
        """途中経過の下書きをアトミックに保存"""
        draft["updated_at"] = datetime.datetime.now().isoformat(timespec="seconds")
        draft_dir = os.path.dirname(self.draft_file)
        if draft_dir:
            os.makedirs(draft_dir, exist_ok=True)
        tmp_path = self.draft_file + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(draft, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self.draft_file)
        except Exception as e:
            print(f"[下書き保存エラー] {e}")
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def _clear_draft(self):
        """完了・破棄時に下書きファイルを削除"""
        if os.path.exists(self.draft_file):
            try:
                os.remove(self.draft_file)
            except Exception as e:
                print(f"[下書き削除エラー] {e}")

    def _sync_state_to_git(self, commit_msg):
        """GitHub Actions実行時に履歴・下書きJSONを自動コミット＆プッシュ"""
        if not os.getenv("GITHUB_ACTIONS"):
            return
        try:
            subprocess.run(["git", "config", "--local", "user.email", "action@github.com"], check=False)
            subprocess.run(["git", "config", "--local", "user.name", "GitHub Action"], check=False)
            subprocess.run(["git", "add", "-A", "sex_tech_history.json", "sex_tech_draft.json"], check=False)
            diff_res = subprocess.run(["git", "diff", "--cached", "--quiet"], check=False)
            if diff_res.returncode == 0:
                print("[GitHub Actions] 変更がないためコミットをスキップしました。")
                return
            subprocess.run(["git", "commit", "-m", commit_msg], check=False)
            subprocess.run(["git", "pull", "--rebase", "--autostash", "origin", "master"], check=False)
            subprocess.run(["git", "push"], check=False)
            print(f"[GitHub Actions] 状態ファイルを自動コミット＆プッシュしました: {commit_msg}")
        except Exception as git_err:
            print(f"[Gitコミット警告] {git_err}")

    def get_related_goods(self, keyword):
        """記事のキーワードに関連するDMM/FANZA商品を取得（アフィリエイト連携）"""
        try:
            items = self.dmm.get_top_fanza_works(service="digital", floor="videoa", hits=4, keyword=keyword)
            return items
        except Exception as e:
            print(f"DMMアイテム取得スキップ: {e}")
            return []

    def call_gemini(self, prompt, max_output_tokens=16384):
        """
        Gemini APIを呼び出し、本文・finishReason・モデル名・usageMetadataを返す。
        複数モデルフォールバック＆指数バックオフ・安全性設定対応。
        """
        if not self.gemini_api_key:
            raise ValueError("GEMINI_API_KEY環境変数が設定されていません。")

        headers = {"Content-Type": "application/json"}
        last_err = None

        for model in GEMINI_CANDIDATE_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.gemini_api_key}"
            attempt = 0
            while attempt < 2:
                payload = {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": 0.75,
                        "maxOutputTokens": max_output_tokens,
                    },
                    "safetySettings": GEMINI_SAFETY_SETTINGS,
                }

                try:
                    resp = requests.post(url, headers=headers, json=payload, timeout=75)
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

    def select_next_topic(self, category_key=None):
        """
        未投稿トピックを優先しつつ、全トピック消化後は
        「投稿回数が少ない順 → 最終投稿日が古い順」で公平に回転させ、
        未使用の切り口（アングル）を割り当てる。
        """
        cat_keys = list(CATEGORIES.keys())
        posted_topic_ids = set(self.history.get("posted_topics", []))
        topic_runs = self.history.get("topic_runs") or {}

        # カテゴリ決定
        if not category_key or category_key not in CATEGORIES:
            last_cat = self.history.get("last_category")
            if last_cat in cat_keys:
                next_idx = (cat_keys.index(last_cat) + 1) % len(cat_keys)
                category_key = cat_keys[next_idx]
            else:
                today = datetime.datetime.now()
                category_key = cat_keys[today.timetuple().tm_yday % len(cat_keys)]

        cat_info = CATEGORIES[category_key]
        topics = cat_info["topics"]

        # 未投稿のトピックを優先
        unposted = [t for t in topics if t["id"] not in posted_topic_ids]
        if unposted:
            selected_topic = dict(unposted[0])
            angle = ARTICLE_ANGLES[0]
            cycle = 1
        else:
            # 投稿回数が少ない順 → 最終投稿日時が古い順 → 定義順
            def sort_key(pair):
                idx, topic = pair
                run_info = topic_runs.get(topic["id"]) or {}
                effective_count = max(1, int(run_info.get("count", 0)))
                last_posted = str(run_info.get("last_posted", ""))
                return (effective_count, last_posted, idx)

            _, base_topic = min(enumerate(topics), key=sort_key)
            selected_topic = dict(base_topic)
            run_info = topic_runs.get(selected_topic["id"]) or {}
            effective_count = max(1, int(run_info.get("count", 0)))
            used_angles = set(run_info.get("used_angles") or [])
            unused_angles = [a for a in ARTICLE_ANGLES if a["key"] not in used_angles]
            if unused_angles:
                angle = unused_angles[0]
            else:
                angle = ARTICLE_ANGLES[effective_count % len(ARTICLE_ANGLES)]
            cycle = effective_count + 1

        selected_topic["base_title"] = selected_topic["title"]
        selected_topic["angle_key"] = angle["key"]
        selected_topic["angle_name"] = angle["name"]
        selected_topic["angle_desc"] = angle["desc"]
        selected_topic["cycle"] = cycle

        return category_key, selected_topic

    def _prepare_topic_variation(self, cat_key, topic_info):
        """
        2周目以降（または過去タイトルと重複するトピック）について、
        切り口（アングル）に特化した新規タイトルと概要をGeminiで生成する。
        1周目でタイトル未使用の場合はそのまま返す。
        """
        topic = dict(topic_info)
        base_title = topic.get("base_title") or topic["title"]
        angle_name = topic.get("angle_name") or ARTICLE_ANGLES[0]["name"]
        angle_desc = topic.get("angle_desc") or ARTICLE_ANGLES[0]["desc"]
        cycle = int(topic.get("cycle", 1))

        posted_titles = list(self.history.get("posted_titles") or [])
        existing_titles = set(posted_titles)
        if topic["id"] in set(self.history.get("posted_topics") or []):
            existing_titles.add(base_title)

        if cycle <= 1 and topic["title"] not in existing_titles:
            return topic

        avoid_list = [base_title] + [t for t in posted_titles[-15:] if t != base_title]
        avoid_block = "\n".join(f"- {t}" for t in avoid_list)
        cat_name = CATEGORIES[cat_key].get("display_name", CATEGORIES[cat_key]["name"])

        prompt = f"""
あなたは男性向け恋愛・セックステクニック専門メディアの敏腕編集長です。
同じ基本テーマを「別の切り口（アングル）」で新たに書き起こすため、読者が思わずクリックしたくなる**全く新しい記事タイトル**と**切り口特化の概要**を作成してください。

【カテゴリ】{cat_name}
【基本テーマ（参考）】{base_title}
【基本の概要】{topic['summary']}
【キーワード】{topic['keyword']}
【今回の切り口（アングル）】{angle_name}
【切り口の説明】{angle_desc}
【周回数】第{cycle}周目

【絶対に被らせてはいけない既存タイトル】
{avoid_block}

【出力ルール】
- 以下のJSON形式のみを出力してください（余計な前置きやコードブロックは不要）。
- title は 32〜58文字程度の自然な日本語で、今回の切り口が一目で伝わり既存タイトルと明確に差別化すること。
- summary は 60〜120文字程度で、この切り口ならではの読者メリットと扱う具体内容を記載すること。

{{"title": "ここに新規タイトル", "summary": "ここに切り口特化の概要"}}
"""

        # APIエラー（429/quota等）は呼び出し元へ伝えて下書き保護・次回再開させる
        api_res = self.call_gemini(prompt, max_output_tokens=1024)
        raw_text = (api_res.get("text") or "").strip()
        cleaned = re.sub(r"^```(?:json|JSON)?\s*", "", raw_text)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()

        new_title = ""
        new_summary = ""
        try:
            m_json = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
            parsed = json.loads(m_json.group(0) if m_json else cleaned)
            if isinstance(parsed, dict):
                new_title = str(parsed.get("title") or "").strip()
                new_summary = str(parsed.get("summary") or "").strip()
        except Exception as parse_err:
            print(f"[タイトル生成JSON解析失敗] {parse_err} -> フォールバックタイトルを使用します。")

        is_valid_title = (
            bool(new_title)
            and len(new_title) <= 80
            and new_title not in existing_titles
            and new_title != base_title
        )
        if not is_valid_title:
            fallback_title = f"【{angle_name}】{base_title}"
            if fallback_title in existing_titles:
                fallback_title = f"【{angle_name}】{base_title}（第{cycle}弾）"
            new_title = fallback_title
            new_summary = f"{topic['summary']} 今回は特に「{angle_name}」（{angle_desc}）に焦点を当てて深掘り解説します。"
        elif not new_summary:
            new_summary = f"{topic['summary']} 今回は「{angle_name}」（{angle_desc}）に特化して実践的に解説します。"

        topic["title"] = new_title
        topic["summary"] = new_summary
        print(f"[新規切り口タイトル決定] ({angle_name} / 第{cycle}周目) {new_title}")
        return topic

    def _build_section_prompt(self, cat_key, topic_info, section_spec, completed_sections):
        """指定セクション用の高品質執筆プロンプトを構築する"""
        category_data = CATEGORIES[cat_key]
        cat_name = category_data["name"]
        display_name = category_data.get("display_name", cat_name)
        title = topic_info["title"]
        summary = topic_info["summary"]
        keyword = topic_info["keyword"]
        base_title = topic_info.get("base_title") or title
        angle_name = topic_info.get("angle_name")
        angle_desc = topic_info.get("angle_desc")

        angle_block = ""
        if angle_name:
            angle_block = (
                f"\n切り口（アングル）: {angle_name}（{angle_desc}）"
                f"\n差別化方針: 基本テーマ「{base_title}」を今回の切り口「{angle_name}」に特化して執筆すること。"
                "一般論の焼き直しを避け、この切り口ならではの具体例・声掛け・NG例・Q&Aを盛り込むこと。"
            )

        prev_summary_lines = []
        for s in ARTICLE_SECTIONS:
            key = s["key"]
            if key in completed_sections:
                h2s = _extract_h2_titles(completed_sections[key])
                tail_text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", completed_sections[key])).strip()[-120:]
                prev_summary_lines.append(
                    f"- [{s['label']}] 見出し: {', '.join(h2s) if h2s else '導入'} / 末尾要約: ...{tail_text}"
                )
        prev_context = "\n".join(prev_summary_lines) if prev_summary_lines else "（まだありません。ここが記事の冒頭です）"

        return f"""
あなたは男性向け総合メディアや人気恋愛・セックステクニック専門サイトで月間数百万PVを獲得する一流のセックスセラピスト兼エディターです。
読者のリアルな悩み（痛がられる、上手くできない、反応が薄い、マンネリなど）に真摯に寄り添い、具体的・解剖学的・心理学的に超実践的な長文記事を【パート分割】で執筆しています。

【記事全体情報】
カテゴリ: {display_name}（{cat_name}）
タイトル: {title}
概要: {summary}
キーワード: {keyword}{angle_block}

【すでに執筆済みのパート（重複せず、自然に繋げてください）】
{prev_context}

【今回あなたが執筆するパート】
パート名: {section_spec['label']}（最低 {section_spec['min_chars']} 文字以上、読者が納得して即実践できる濃密な内容にしてください）
{section_spec['instruction']}

【厳守する出力ルール（最重要）】
1. 出力は `<section class="st-section">` で始まり `</section>` で終わるHTMLのみにしてください。
2. `<style>` タグ、`<html>`、`<head>`、`<body>`、`<!DOCTYPE>` は絶対に書かないでください（CSSはサイト側で用意済みです）。
3. Markdown記法（` ```html `、` ``` `、`**太字**`、`# 見出し`）は一切使わず、必ず純粋なHTMLタグ（`<strong>`、`<h2>`、`<h3>`、`<ul>`、`<p>` 等）を使ってください。
4. 使える定義済みCSSクラス一覧（これらを活用して美しく読みやすく構成してください）:
   - 目次: `.st-toc` > `.st-toc-title` + `<ol>`
   - ポイント枠: `.st-point-box` > `.st-point-title`
   - ステップカード: `.st-step-card` > `.st-step-badge`
   - 吹き出しアドバイス: `.st-speech-box` > `.st-speech-avatar` + `.st-speech-bubble`
   - NG行為ボックス: `.st-ng-box` > `.st-ng-title`
   - 強さ・速度スケール: `.st-scale-box` > `.st-scale-row` > (`.st-scale-label` + `.st-scale-bar` > `.st-scale-fill`)
   - Q&Aボックス: `.st-qa-box` > (`.st-qa-q` + `.st-qa-a`)
   - チェックリスト: `<ul class="st-checklist">`
5. すべての `<div>` と `<section>` を漏れなく閉じてから出力を完了してください。
6. 露骨すぎる卑猥表現は避け、上品かつ官能的で伝わりやすい医学・心理学的トーンを維持してください。
7. 記事全体で同じ説明の使い回しを避け、このパートならではの具体的な情報（解剖学的根拠・指/腰/舌の正確な動かし方・1〜10スケール・声掛け例）を惜しみなく書いてください。
"""

    def _build_continuation_prompt(self, cat_key, topic_info, section_spec, partial_html):
        """トークン上限等で途中切断されたセクションの続きを書かせるプロンプト"""
        category_data = CATEGORIES[cat_key]
        display_name = category_data.get("display_name", category_data["name"])
        tail_html = partial_html[-3000:] if len(partial_html) > 3000 else partial_html
        base_title = topic_info.get("base_title") or topic_info["title"]
        angle_name = topic_info.get("angle_name")
        angle_desc = topic_info.get("angle_desc")
        angle_line = ""
        if angle_name:
            angle_line = (
                f"\n【切り口（アングル）】{angle_name}（{angle_desc}）"
                f"\n【差別化方針】基本テーマ「{base_title}」の一般論ではなく、この切り口「{angle_name}」に特化して締めくくること。"
            )

        return f"""
あなたは先ほど途中まで執筆したセックステクニック記事のHTMLセクションを、中断地点から最後まで完成させるプロのエディターです。

【記事タイトル】{topic_info['title']}（カテゴリ: {display_name}）{angle_line}
【作成中パート】{section_spec['label']}
【このパートの要件】
{section_spec['instruction']}

【すでに書かれたHTMLの末尾（ここから直後に続けてください）】
{tail_html}

【厳守ルール】
1. 上記の末尾より前の文章は絶対に繰り返さず、**途切れた文字・タグの直後**から自然に続けてください。
2. `<style>` タグ、`<html>`、`<head>`、`<body>`、Markdown記法（` ``` `、`**`）は一切出力しないでください。
3. 未完了の内容をすべて充実した文章で書き切り、開いているすべてのHTMLタグ（`</div>`、`</p>`、`</section>` など）を正しく閉じて終了してください。
"""

    def _assemble_full_html(self, cat_key, topic_info, combined_body, upload_eyecatch=True):
        """完成した本文HTMLにスタイル・アイキャッチ・関連商品・収益化枠を結合する"""
        category_data = CATEGORIES[cat_key]
        cat_name = category_data["name"]
        cat_icon = category_data["icon"]
        display_name = category_data.get("display_name", cat_name)
        title = topic_info["title"]
        keyword = topic_info["keyword"]

        related_items = self.get_related_goods(keyword.split()[0])

        items_html = ""
        eyecatch_img_url = ""
        if related_items:
            items_cards = ""
            for item in related_items[:3]:
                it_title = sanitize_text(item.get("title", ""))
                aff_url = item.get("affiliateURL", "") or item.get("URL", "")
                img_url = item.get("imageURL", {}).get("large", "")
                if not eyecatch_img_url and img_url:
                    eyecatch_img_url = img_url

                if aff_url and img_url:
                    items_cards += f"""
                    <div style="background:#fff; border:1px solid #eee; border-radius:10px; padding:12px; display:flex; gap:12px; align-items:center;">
                        <a href="{aff_url}" target="_blank" rel="noopener" style="flex-shrink:0;">
                            <img src="{img_url}" alt="{it_title}" style="width:90px; height:auto; border-radius:6px; box-shadow:0 2px 8px rgba(0,0,0,0.1);" />
                        </a>
                        <div style="flex-grow:1;">
                            <a href="{aff_url}" target="_blank" rel="noopener" style="font-size:13px; font-weight:bold; color:#333; text-decoration:none; line-height:1.4; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden;">
                                {it_title}
                            </a>
                            <div style="margin-top:6px; display:flex; justify-content:space-between; align-items:center;">
                                <span style="font-size:12px; color:#e91e63; font-weight:bold;">実践・参考作品</span>
                                <a href="{aff_url}" target="_blank" rel="noopener" style="display:inline-block; background:linear-gradient(135deg, #e91e63, #ff4081); color:#fff; font-size:11px; font-weight:bold; padding:4px 10px; border-radius:15px; text-decoration:none;">詳細を見る &gt;</a>
                            </div>
                        </div>
                    </div>
                    """

            if items_cards:
                items_html = f"""
                <div style="margin:35px 0 25px 0; background:#fdf7f9; border:1px solid #f8bbd0; border-radius:14px; padding:18px;">
                    <div style="font-size:15px; font-weight:bold; color:#c2185b; margin-bottom:12px; display:flex; align-items:center; gap:6px;">
                        <span>🎁</span>
                        <span>実践の参考に！あわせてチェックしたい関連アイテム＆作品</span>
                    </div>
                    <div style="display:flex; flex-direction:column; gap:10px;">
                        {items_cards}
                    </div>
                </div>
                """

        eyecatch_html = ""
        if eyecatch_img_url:
            final_img = self.livedoor.upload_image(eyecatch_img_url) if upload_eyecatch else eyecatch_img_url
            best_aff = related_items[0].get("affiliateURL") or related_items[0].get("URL", "")
            eyecatch_html = f"""
            <div class="st-eyecatch" style="text-align: center; margin: 0 auto 25px auto; max-width: 720px;">
                <a href="{best_aff}" target="_blank" rel="noopener" style="display: block; position: relative; overflow: hidden; border-radius: 12px; box-shadow: 0 6px 20px rgba(0,0,0,0.12);">
                    <img src="{final_img}" alt="{title}" style="width: 100%; height: auto; display: block; object-fit: cover; max-height: 420px; transition: transform 0.3s ease;">
                    <span style="position: absolute; bottom: 10px; right: 10px; background: rgba(0,0,0,0.75); color: #fff; font-size: 11px; padding: 4px 10px; border-radius: 4px; backdrop-filter: blur(4px);">PR / 実践イメージ</span>
                </a>
            </div>
            """

        custom_styles = """
        <style>
        .st-article-body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            color: #2c3e50;
            line-height: 1.85;
            font-size: 15.5px;
            max-width: 820px;
            margin: 0 auto;
        }
        .st-article-body p {
            margin: 14px 0;
        }
        .st-section {
            margin-bottom: 24px;
        }
        .st-eyecatch img:hover {
            transform: scale(1.02);
        }
        .st-article-body h2 {
            font-size: 20px;
            font-weight: 800;
            color: #1a1a2e;
            background: linear-gradient(135deg, #fce4ec 0%, #f3e5f5 100%);
            border-left: 5px solid #e91e63;
            padding: 12px 18px;
            border-radius: 0 10px 10px 0;
            margin: 36px 0 18px 0;
            line-height: 1.45;
        }
        .st-article-body h3 {
            font-size: 17px;
            font-weight: 700;
            color: #333;
            border-bottom: 2px solid #ff80ab;
            padding-bottom: 6px;
            margin: 22px 0 12px 0;
            line-height: 1.45;
        }
        .st-toc {
            background: #fdf8fb;
            border: 1px solid #f4c6d7;
            border-radius: 12px;
            padding: 18px 22px;
            margin: 24px 0 30px 0;
        }
        .st-toc-title {
            font-weight: 800;
            font-size: 15px;
            color: #c2185b;
            margin-bottom: 10px;
        }
        .st-toc ol {
            margin: 0;
            padding-left: 22px;
        }
        .st-toc li {
            margin: 6px 0;
        }
        .st-toc a {
            color: #374151;
            text-decoration: none;
            border-bottom: 1px dotted #d8a1b6;
        }
        .st-toc a:hover {
            color: #e91e63;
        }
        .st-point-box {
            background: #fff9fa;
            border: 1px solid #ffccd5;
            border-radius: 12px;
            padding: 18px 20px;
            margin: 20px 0;
            box-shadow: 0 3px 10px rgba(255, 64, 129, 0.05);
        }
        .st-point-title {
            font-weight: 800;
            color: #c2185b;
            font-size: 15px;
            margin-bottom: 8px;
        }
        .st-step-card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 18px 20px;
            margin: 18px 0;
            border-left: 4px solid #9c27b0;
            box-shadow: 0 2px 6px rgba(0,0,0,0.03);
        }
        .st-step-badge {
            display: inline-block;
            background: linear-gradient(135deg, #9c27b0, #e91e63);
            color: #fff;
            font-size: 12px;
            font-weight: 700;
            padding: 3px 11px;
            border-radius: 999px;
            margin-bottom: 8px;
            letter-spacing: 0.04em;
        }
        .st-speech-box {
            display: flex;
            align-items: flex-start;
            gap: 12px;
            margin: 22px 0;
        }
        .st-speech-avatar {
            flex-shrink: 0;
            width: 56px;
            height: 56px;
            border-radius: 50%;
            background: linear-gradient(135deg, #fce4ec, #e1bee7);
            border: 2px solid #f48fb1;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 11px;
            font-weight: 800;
            color: #880e4f;
            text-align: center;
            line-height: 1.2;
            padding: 4px;
            box-sizing: border-box;
        }
        .st-speech-bubble {
            position: relative;
            background: #f8fafc;
            border: 1px solid #cbd5e1;
            border-radius: 12px;
            padding: 14px 16px;
            font-size: 14.5px;
            color: #334155;
            flex-grow: 1;
        }
        .st-ng-box {
            background: #fff5f5;
            border: 1px solid #fecaca;
            border-left: 5px solid #e11d48;
            border-radius: 10px;
            padding: 16px 18px;
            margin: 18px 0;
        }
        .st-ng-title {
            font-weight: 800;
            color: #be123c;
            font-size: 15.5px;
            margin-bottom: 8px;
        }
        .st-scale-box {
            background: #f5f3ff;
            border: 1px solid #ddd6fe;
            border-radius: 10px;
            padding: 14px 16px;
            margin: 18px 0;
        }
        .st-scale-row {
            display: flex;
            align-items: center;
            gap: 10px;
            margin: 8px 0;
            font-size: 13.5px;
        }
        .st-scale-label {
            flex: 0 0 110px;
            font-weight: 700;
            color: #4c1d95;
        }
        .st-scale-bar {
            flex: 1;
            height: 12px;
            background: #ede9fe;
            border-radius: 999px;
            overflow: hidden;
        }
        .st-scale-fill {
            height: 100%;
            background: linear-gradient(90deg, #a855f7, #ec4899);
            border-radius: 999px;
        }
        .st-qa-box {
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 16px 18px;
            margin: 16px 0;
        }
        .st-qa-q {
            font-weight: 800;
            color: #1e293b;
            font-size: 15px;
            margin-bottom: 8px;
            padding-left: 4px;
            border-left: 3px solid #ec4899;
        }
        .st-qa-a {
            font-size: 14.5px;
            color: #334155;
        }
        .st-checklist {
            list-style: none;
            padding: 16px 20px;
            margin: 18px 0;
            background: #f0fdf4;
            border: 1px solid #bbf7d0;
            border-radius: 12px;
        }
        .st-checklist li {
            position: relative;
            padding-left: 26px;
            margin: 10px 0;
            color: #166534;
            font-weight: 600;
        }
        .st-checklist li::before {
            content: "✔";
            position: absolute;
            left: 0;
            top: 0;
            color: #16a34a;
            font-weight: 900;
        }
        .st-tag-pill {
            display: inline-block;
            background: linear-gradient(135deg, #e91e63, #ff4081);
            color: white;
            font-size: 13px;
            font-weight: bold;
            padding: 4px 14px;
            border-radius: 16px;
            margin-bottom: 12px;
            box-shadow: 0 2px 8px rgba(233, 30, 99, 0.3);
        }
        @media (max-width: 600px) {
            .st-article-body { font-size: 15px; line-height: 1.78; }
            .st-article-body h2 { font-size: 18px; padding: 10px 14px; }
            .st-speech-box { flex-direction: column; }
            .st-scale-label { flex: 0 0 88px; font-size: 12.5px; }
        }
        </style>
        """

        monetize_html = build_monetize_section(subject=keyword.split()[0], mode="technique")

        full_html = f"""
        {custom_styles}
        <div class="st-article-body">
            <div style="margin-bottom: 15px; text-align: center;">
                <span class="st-tag-pill">{cat_icon} {display_name}</span>
            </div>
            {eyecatch_html}
            {combined_body}
            {items_html}
            {monetize_html}
            <div style="margin-top: 40px; padding: 20px; background: #f8f9fa; border-radius: 12px; text-align: center; font-size: 13px; color: #777;">
                <p>※本記事は一般的な知識・テクニックおよびパートナーとの円滑なコミュニケーション向上を目的とした情報提供です。無理な行為や痛みを伴う行為は避け、お互いの同意と安全を最優先にお楽しみください。</p>
            </div>
        </div>
        """

        tags = [cat_name]
        if cat_name != "セックステクニック":
            tags.append("セックステクニック")
        tags.append(keyword.split()[0])

        return title, full_html, display_name, tags

    def generate_or_resume_draft(self, category_key=None, dry_run=False, discard_draft=False, max_sections_per_run=None):
        """
        下書きファイルを読み込みながら4パート構成で高品質記事を生成・継続する。
        トークン上限・エラー・検証NG時は絶対に投稿せず、下書きを保存して ('DEFERRED_DRAFT') を返す。
        戻り値: (status, draft_or_info)
          - ("COMPLETE", {"category_key", "topic", "combined_body", "draft"})
          - ("DEFERRED_DRAFT", draft)
        """
        if discard_draft:
            print("[下書き破棄] 既存の下書きを破棄して新規作成します。")
            self._clear_draft()

        draft = self._load_draft()
        if draft and draft.get("status") == "in_progress":
            draft_cat = draft.get("category_key")
            if category_key and category_key != draft_cat:
                print(
                    f"[下書き保護] 未完了の下書き（カテゴリ: {draft_cat} / テーマ: {draft.get('topic', {}).get('title', '')}）が存在するため、"
                    f"上書きを中止します。先に完了させるか --discard-draft を指定してください。"
                )
                return "DEFERRED_DRAFT", draft
            chosen_cat = draft_cat
            topic_info = draft["topic"]
            print(
                f"[下書き再開] 前回未完了の記事を続きから製作します: [{topic_info['title']}] "
                f"(完了済み: {len(draft.get('completed_sections', {}))}/{len(ARTICLE_SECTIONS)}パート)"
            )
        else:
            chosen_cat, topic_info = self.select_next_topic(category_key)
            now_iso = datetime.datetime.now().isoformat(timespec="seconds")
            draft = {
                "status": "in_progress",
                "category_key": chosen_cat,
                "topic": topic_info,
                "title_prepared": False,
                "completed_sections": {},
                "partial_section": None,
                "attempts": 0,
                "created_at": now_iso,
                "updated_at": now_iso,
                "last_error": None,
            }

        draft["attempts"] = draft.get("attempts", 0) + 1
        self._save_draft(draft)

        if not draft.get("title_prepared", True):
            try:
                topic_info = self._prepare_topic_variation(chosen_cat, topic_info)
                draft["topic"] = topic_info
                draft["title_prepared"] = True
                draft["last_error"] = None
                self._save_draft(draft)
            except Exception as prep_err:
                draft["last_error"] = f"Title variation error: {prep_err}"
                self._save_draft(draft)
                if not dry_run:
                    self._sync_state_to_git("Save in-progress sex technique draft [skip ci]")
                print(
                    f"[投稿見送り] 新規タイトル・切り口生成でAPIエラーが発生したため投稿せず下書きを保存しました。次回実行時に再試行します。\n  詳細: {prep_err}"
                )
                return "DEFERRED_DRAFT", draft

        cat_info = CATEGORIES[chosen_cat]
        print("==================================================")
        print("【セックステクニック自動投稿・製作開始】")
        print(f"日時: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"選択カテゴリー: {cat_info['display_name']} (内部名: {cat_info['name']} / key: {chosen_cat})")
        if topic_info.get("angle_name"):
            print(f"切り口（アングル）: {topic_info['angle_name']} (第{topic_info.get('cycle', 1)}周目)")
        print(f"選択テーマ: {topic_info['title']}")
        print(f"試行回数: {draft['attempts']}回目")
        print("==================================================")

        completed_sections = draft.setdefault("completed_sections", {})
        processed_this_run = 0

        for idx, sec in enumerate(ARTICLE_SECTIONS, start=1):
            sec_key = sec["key"]
            if sec_key in completed_sections:
                print(f"[パート {idx}/{len(ARTICLE_SECTIONS)}] {sec['label']} -> 作成済み（スキップ）")
                continue

            if max_sections_per_run is not None and processed_this_run >= max_sections_per_run:
                print(
                    f"[制作途中・次回継続] max_sections_per_run={max_sections_per_run} に到達したため投稿を見送り、下書きを保存しました。"
                )
                self._save_draft(draft)
                if not dry_run:
                    self._sync_state_to_git("Save in-progress sex technique draft [skip ci]")
                return "DEFERRED_DRAFT", draft

            partial = draft.get("partial_section")
            is_continuing = isinstance(partial, dict) and partial.get("key") == sec_key
            existing_html = partial.get("html", "") if is_continuing else ""
            prev_continuations = partial.get("continuations", 0) if is_continuing else 0

            if is_continuing:
                print(f"[パート {idx}/{len(ARTICLE_SECTIONS)}] {sec['label']} -> 続きから生成中 (継続 {prev_continuations + 1}回目)...")
                prompt = self._build_continuation_prompt(chosen_cat, topic_info, sec, existing_html)
            else:
                print(f"[パート {idx}/{len(ARTICLE_SECTIONS)}] {sec['label']} -> 新規生成中...")
                prompt = self._build_section_prompt(chosen_cat, topic_info, sec, completed_sections)

            try:
                api_res = self.call_gemini(prompt)
            except Exception as api_err:
                draft["last_error"] = f"API error at section {sec_key}: {api_err}"
                self._save_draft(draft)
                if not dry_run:
                    self._sync_state_to_git("Save in-progress sex technique draft [skip ci]")
                print(f"[投稿見送り] Gemini API呼び出しエラーのため投稿せず下書きを保存しました。次回実行時に続きから製作します。\n  詳細: {api_err}")
                return "DEFERRED_DRAFT", draft

            processed_this_run += 1
            raw_text = api_res["text"]
            finish_reason = api_res["finish_reason"]
            model_used = api_res["model"]
            usage = api_res.get("usage", {})
            print(
                f"  -> model={model_used} / finishReason={finish_reason} / "
                f"usage={usage.get('candidatesTokenCount', '?')} out tokens"
            )

            if is_continuing:
                combined_html = _merge_continuation_html(existing_html, raw_text)
            else:
                combined_html = _clean_generated_html(raw_text)

            if finish_reason == "MAX_TOKENS":
                draft["partial_section"] = {
                    "key": sec_key,
                    "html": combined_html,
                    "finish_reason": "MAX_TOKENS",
                    "continuations": prev_continuations + 1,
                }
                draft["last_error"] = f"MAX_TOKENS at section {sec_key}"
                self._save_draft(draft)
                if not dry_run:
                    self._sync_state_to_git("Save in-progress sex technique draft [skip ci]")
                print("トークン上限に達したため投稿を見送り、下書きを保存しました。次回実行時に続きから製作します。")
                return "DEFERRED_DRAFT", draft

            # finish_reason == "STOP"
            is_valid, reason = _validate_section_html(combined_html, sec)
            if is_valid:
                plain_len = _plain_text_length(combined_html)
                print(f"  -> [検証OK] {sec['label']} 完了 (本文 {plain_len}文字)")
                completed_sections[sec_key] = combined_html
                draft["partial_section"] = None
                draft["last_error"] = None
                self._save_draft(draft)
            else:
                print(f"  -> [検証NG] {sec['label']}: {reason}")
                looks_truncated = (
                    _has_mid_tag_truncation(combined_html)
                    or not _check_balanced_tags(combined_html, ("div", "section"))[0]
                )
                if looks_truncated and not re.search(r"<style\b", combined_html, flags=re.IGNORECASE):
                    draft["partial_section"] = {
                        "key": sec_key,
                        "html": combined_html,
                        "finish_reason": "INVALID_TRUNCATED",
                        "continuations": prev_continuations + 1,
                    }
                    print("  -> 途中切れの可能性があるため部分保存しました。次回実行時に続きから仕上げます。")
                else:
                    draft["partial_section"] = None
                    print("  -> 品質基準未達のため本パートは保存せず、次回実行時に再生成します。")
                draft["last_error"] = f"Validation failed at section {sec_key}: {reason}"
                self._save_draft(draft)
                if not dry_run:
                    self._sync_state_to_git("Save in-progress sex technique draft [skip ci]")
                print("[投稿見送り] 品質検証を通過しなかったため投稿せず下書きを保存しました。")
                return "DEFERRED_DRAFT", draft

        # 全パート完了 -> 全体検証
        combined_body = "\n".join(completed_sections[s["key"]] for s in ARTICLE_SECTIONS)
        full_valid, full_reason = _validate_full_article_html(combined_body)
        if not full_valid:
            draft["last_error"] = f"Full validation failed: {full_reason}"
            self._save_draft(draft)
            if not dry_run:
                self._sync_state_to_git("Save in-progress sex technique draft [skip ci]")
            print(f"[全体検証NG] {full_reason}。投稿を見送り、下書きを保持します。")
            return "DEFERRED_DRAFT", draft

        total_chars = _plain_text_length(combined_body)
        h2_total = len(_extract_h2_titles(combined_body))
        print(f"[全パート完成・検証OK] 合計本文 {total_chars}文字 / 見出し(h2) {h2_total}個")
        return "COMPLETE", {
            "category_key": chosen_cat,
            "topic": topic_info,
            "combined_body": combined_body,
            "draft": draft,
        }

    def post_single_article(self, category_key=None, dry_run=False, publish=True, discard_draft=False, max_sections_per_run=None):
        """1本の高品質セックステクニック記事を製作（または前回下書きから継続）し、完成した場合のみ投稿"""
        original_draft_file = self.draft_file
        if dry_run and os.path.abspath(self.draft_file) == os.path.abspath(DRAFT_FILE):
            preview_dir = os.path.join(os.path.dirname(__file__), "scratch")
            os.makedirs(preview_dir, exist_ok=True)
            self.draft_file = os.path.join(preview_dir, "sex_tech_draft_dryrun.json")

        try:
            status, payload = self.generate_or_resume_draft(
                category_key=category_key,
                dry_run=dry_run,
                discard_draft=discard_draft,
                max_sections_per_run=max_sections_per_run,
            )
            if status != "COMPLETE":
                return None, "DEFERRED_DRAFT"

            chosen_cat = payload["category_key"]
            topic_info = payload["topic"]
            topic_id = topic_info.get("id")
            combined_body = payload["combined_body"]

            title, full_html, display_name, tags = self._assemble_full_html(
                chosen_cat,
                topic_info,
                combined_body,
                upload_eyecatch=not dry_run,
            )

            if dry_run:
                preview_dir = os.path.join(os.path.dirname(__file__), "scratch")
                os.makedirs(preview_dir, exist_ok=True)
                preview_path = os.path.join(preview_dir, f"sex_tech_{chosen_cat}_preview.html")
                with open(preview_path, "w", encoding="utf-8") as f:
                    f.write(f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
</head>
<body style="background:#f0f2f5; padding:20px; margin:0;">
<div style="max-width:860px; margin:0 auto; background:#fff; padding:25px; border-radius:12px; box-shadow:0 4px 20px rgba(0,0,0,0.08);">
<h1 style="font-size:22px; color:#1a1a2e; margin-bottom:20px;">{title}</h1>
<p style="color:#666; font-size:13px;">カテゴリー: {tags}</p>
{full_html}
</div>
</body>
</html>""")
                self._clear_draft()
                print(f"[プレビュー保存完了] {preview_path}")
                return title, preview_path

            # ライブドアブログへ投稿
            print(f"ライブドアブログへ投稿しています: {title}")
            print(f"投稿先ブログID: {self.blog_id} / カテゴリータグ: {tags}")
            res = self.livedoor.post_article(
                title=title,
                content=full_html,
                categories=tags,
                publish=publish
            )

            if res:
                print("セックステクニック記事の投稿に成功しました！")
                if "posted_topics" not in self.history:
                    self.history["posted_topics"] = []
                was_already_posted = bool(topic_id and topic_id in self.history["posted_topics"])
                if topic_id and topic_id not in self.history["posted_topics"]:
                    self.history["posted_topics"].append(topic_id)

                if topic_id:
                    topic_runs = self.history.setdefault("topic_runs", {})
                    entry = topic_runs.setdefault(
                        topic_id,
                        {
                            "count": 1 if was_already_posted else 0,
                            "last_posted": "",
                            "used_angles": [],
                        },
                    )
                    entry["count"] = max(int(entry.get("count", 0)), 1 if was_already_posted else 0) + 1
                    entry["last_posted"] = datetime.datetime.now().isoformat(timespec="seconds")
                    angle_key = topic_info.get("angle_key")
                    if angle_key:
                        used_angles = list(entry.get("used_angles") or [])
                        if len(used_angles) >= len(ARTICLE_ANGLES):
                            used_angles = [angle_key]
                        elif angle_key not in used_angles:
                            used_angles.append(angle_key)
                        entry["used_angles"] = used_angles

                posted_titles = self.history.setdefault("posted_titles", [])
                if title and title not in posted_titles:
                    posted_titles.append(title)
                if len(posted_titles) > 200:
                    self.history["posted_titles"] = posted_titles[-200:]

                self.history["last_category"] = chosen_cat
                self._save_history()
                self._clear_draft()
                self._sync_state_to_git("Update sex technique history [skip ci]")

                # 投稿記事のURLを抽出して通知
                try:
                    import xml.etree.ElementTree as ET
                    from notifier import ArticleNotifier
                    root = ET.fromstring(res)
                    ns = {'atom': 'http://www.w3.org/2005/Atom'}
                    alt_links = [l.attrib.get('href') for l in root.findall('atom:link', ns) if l.attrib.get('rel') == 'alternate']
                    art_url = alt_links[0] if alt_links else f"https://{self.blog_id}.livedoor.blog/"

                    notifier = ArticleNotifier()
                    notifier.send_notification_email(title=title, article_url=art_url, category=display_name)
                except Exception as notify_err:
                    print(f"通知処理エラー: {notify_err}")

                return title, res
            else:
                print("投稿に失敗しました。下書きファイルは次回リトライのため保持します。")
                return None, None
        finally:
            self.draft_file = original_draft_file

    def post_all_categories(self, dry_run=False, publish=True, delay_sec=15):
        """全7カテゴリー（SEX大全、前戯、体位、性感帯、オーラル、心理、グッズ）を1本ずつ順次投稿"""
        print("★★★ 全7カテゴリーの一括記事生成・投稿を開始します ★★★")
        results = []
        for cat_key in CATEGORIES.keys():
            print(f"\n--- カテゴリー [{CATEGORIES[cat_key]['display_name']}] 処理中 ---")
            try:
                title, res = self.post_single_article(category_key=cat_key, dry_run=dry_run, publish=publish)
                results.append((cat_key, title, bool(res)))
            except Exception as e:
                print(f"[エラー] カテゴリー {cat_key} の生成・投稿に失敗: {e}")
                results.append((cat_key, str(e), False))

            if not dry_run and cat_key != list(CATEGORIES.keys())[-1]:
                print(f"API負荷軽減のため {delay_sec} 秒待機中...")
                time.sleep(delay_sec)

        print("\n★★★ 全カテゴリーの処理結果まとめ ★★★")
        for cat, t, ok in results:
            status_str = "成功" if ok else "失敗"
            print(f"・[{CATEGORIES.get(cat, {}).get('display_name', cat)}]: {status_str} ({t})")
        return results


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description="セックステクニック自動投稿エンジン")
    parser.add_argument("--blog-id", type=str, default="ranking000", help="投稿先ブログID (デフォルト: ranking000)")
    parser.add_argument("--category", type=str, default=None, choices=list(CATEGORIES.keys()), help="特定カテゴリ指定")
    parser.add_argument("--all-categories", action="store_true", help="全7カテゴリーを順番に1本ずつ生成・投稿")
    parser.add_argument("--dry-run", action="store_true", help="ブログ投稿せずHTMLプレビューのみ生成")
    parser.add_argument("--draft", action="store_true", help="下書きとして投稿")
    parser.add_argument("--discard-draft", action="store_true", help="保存済みの未完了下書きを破棄して新規作成")
    parser.add_argument("--max-sections-per-run", type=int, default=None, help="1回の実行で生成する最大パート数（テスト・分割用）")
    args = parser.parse_args()

    engine = SexTechniqueEngine(blog_id=args.blog_id)

    if args.all_categories:
        engine.post_all_categories(dry_run=args.dry_run, publish=not args.draft)
    else:
        engine.post_single_article(
            category_key=args.category,
            dry_run=args.dry_run,
            publish=not args.draft,
            discard_draft=args.discard_draft,
            max_sections_per_run=args.max_sections_per_run,
        )
