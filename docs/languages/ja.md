# Japanese (`ja`)

Translated by a machine on 2026-12-24 and waiting for somebody who speaks Japanese and plays the game to read it through. The file is `web/src/lang/ja.json`. See [README.md](README.md) for how to help.

## Terms

One word for one thing. If you change a term, change it everywhere.

| English | Japanese |
|---|---|
| cockpit / fleet / wing / hub / agent | コックピット / フリート / ウィング / ハブ / エージェント |
| wingmates | 僚機 |
| op, ops | 作戦 |
| live op / running / forming | 実施中 / 進行中 / 集合中 |
| commander / deputy / lead | 指揮官 / 副指揮官 / リーダー |
| slot / reserve / waitlist | 枠 / 予備 / キャンセル待ち |
| prep | 準備 |
| ready check / ready | レディチェック / レディ |
| Go | 開始 |
| after-action report | 作戦後レポート |
| Actions | アクション (アクションを使う, never 押す) |
| guarded actions | ガード付きアクション |
| Full control / watch only | フルコントロール / 閲覧のみ |
| layout / theme / design / panel / gauge / part | レイアウト / テーマ / デザイン / パネル / ゲージ / パーツ |
| Center stage / Grid / Context deck / Custom | センターステージ / グリッド / コンテキストデッキ / カスタム |
| roster / card / Looks | 名簿 / カード / 外観 |
| Settings' tabs | 外観 / レイアウト / 表示 / アラート / エージェント |
| invite / device / pairing | 招待 / デバイス / ペアリング |
| tray | タスクトレイ |
| sign in / link this PC / unlink | サインイン / このPCをリンク / リンク解除 |
| member / officer / admin / rank / org | メンバー / 士官 / 管理者 / 階級 / 組織 |
| standing wing / pick-up wing | 常設ウィング / 臨時ウィング |
| problem report / mark this moment | 問題レポート / この瞬間をマーク |
| contract / objective | ミッション / 目標 |
| armistice zone | 休戦ゾーン |
| quantum travel / drive / fuel | 量子航行 / 量子ドライブ / 量子燃料 |
| hydrogen fuel | 水素燃料 |
| shields / hull / landing gear | シールド / 船体 / 着陸装置 |
| coupled / decoupled | 結合 / 分離 |
| cruise control | 定速航行 |
| countermeasures / decoy / noise | 防衛措置 / デコイ / ノイズ |
| jurisdiction / monitored space | 管轄 / 監視空域 |
| injuries (minor / moderate / severe) | 負傷 (軽傷 / 中等傷 / 重傷) |
| incapacitated / downed / respawn | 戦闘不能 / ダウン / リスポーン |
| health / oxygen / hunger / thirst | ヘルス / 酸素 / 空腹 / 渇き |
| in a ship / aboard / on foot | 搭乗中 / 乗船中 / 徒歩 |
| warning / caution | 警告 / 注意 |

The design names (Precision, Holo, Glass, Instrument, Bold) stay in English. Short chips keep their Latin letters where Japanese wouldn't fit (ARM, SRV, SHLD, HP, O2, QT).

## Where the game's own Japanese was unclear

- Contract: the game uses ミッション, 任務 and 仕事. This file uses ミッション.
- Quantum: the game uses both 量子 and クアンタム. This file uses 量子.
- Coupled and decoupled: the game has 結合 / 分離 and also デカップルド. This file uses the first pair.
- Hydrogen fuel: the game says プラズマ燃料. This file says 水素燃料.

## What to read first

1. The trust questions: joining and linking a fleet, Other devices (Actions, guarded actions, Full control), sharing looks, updates, and the notes on what a problem report sends.
2. Game terms against what you see in the game, above all ミッション, 防衛措置, 結合 / 分離 and 戦闘不能.
3. Ops words: 作戦, 枠, 予備, レディチェック, 準備.
4. Tight labels on the real pages: fleet cards, the roster's tags, the Command view's chips, the Power panel, Actions buttons.
5. Spacing: there is no space between Japanese and Latin letters (このPC), only between a label and its value.

## Errors

The `error.*` strings are what the hub and the agent answer when something can't be done. Each is the English sentence said again, and many are marked `locked`, so they say who may do what exactly as the English does.

Terms the table above doesn't have:

| English | Japanese |
|---|---|
| name service / secure address | ネームサービス / 安全なアドレス |
| certificate / certificate authority / certificate request | 証明書 / 認証局 / 証明書要求 |
| key (API key, hotkey, keyboard) / key (of a certificate) | キー / 鍵 |
| scope (of an API key) | スコープ |
| membership | メンバー資格 |
| signature / code-signed / publisher / checksum | 署名 / コード署名 / 発行元 / チェックサム |
| releases page / test build | リリースページ / テストビルド |
| screenshot / the Screenshot button | スクリーンショット / 「スクショ」ボタン (its name in Actions) |
| Print Screen / Snipping Tool | Print Screenキー / Snipping Tool |
| cargo panel / cargo list / mining HUD | 貨物パネル / 貨物リスト / 採掘のHUD (the game's own) |
| mining ship / carrier | 採掘船 / 運搬用 |
| bag / bag type / bag slot / rack | バッグ / バッグの種類 / バッグスロット / ラック |
| attached / stowed | 装着 / 収納 |
| ore / quality / rate / station | 鉱石 / 品質 / 単価 / ステーション |
| a ship's type, as the game names it | 機種 |
| tool records / session | ツールの記録 / セッション |
| prep item / crew slot | 準備項目 / クルー枠 |
| key bindings | キー割り当て |
| the window in front | 前面のウィンドウ |
| run as administrator | 管理者として実行 |
| Try again. | もう一度お試しください。 |
| NPC / defence turret | NPC / 防衛タレット |
| nav point / party member / point of interest | ナビ地点 / パーティーメンバー / 注目地点 (a route's destination with no name of its own) |
| refined material | 精製済みの素材 |
| stick / gamepad | スティック / ゲームパッド |
| a former member | 元メンバー |
| camera | カメラ |

How they're written:

- An answer to a program (a bot, a script) keeps the names the program sends (`action`, `grants`, `kind`) and its values (`tap`, `stable`) as they are, in a plain です sentence. Where the English has no full stop, there is no 。.
- "No such op" and its kin are その作戦はありません, and "X is at most N characters" is Xは最大N文字です.
- A sentence that says who does something ("The commander, the deputy and the team's lead add objectives") is …するのは、指揮官、副指揮官、そのチームのリーダーです. With "Only" it is …できるのは…だけです.
- **What a device did** (`error.notice.*`) follows the device's name. The frame `act.device.did` was `{device} {did}` and is now `{device}：{did}`, and each string is a ました sentence without 。: レイアのタブレット：あなたのレイアウトを変更しました.
- **Capture Cargo** is left in English, because the Tools pages aren't in Japanese yet. When they are, use the tool's Japanese name in the seven `error.capture.none_taken*` strings.
- The fourteen `error.capture.none_taken*` and `error.capture.switch_to_game*` strings begin with why the key couldn't be used. Six of the seven beginnings are Actions' own sentences (`act.status.blocked`, `no_bindings`, `not_in_front`, `too_fast`, `unknown`, `unsupported`), and they read the same, word for word: change one and change the other.

Read these first, because the translator wasn't sure:

1. `error.capture.none_taken*` and `error.capture.switch_to_game*`: the seven beginnings (キーをゲームに送れませんでした。 Star Citizenが前面のウィンドウではありません。 速すぎます。使えるアクションは1秒間に最大10回です。 and the rest).
2. The mining words in `error.mining.*`: バッグ for bag (the game's item is an Ore Pod, which it doesn't name in Japanese), バッグスロット, ラック, 単価 for rate and 機種 for a ship's type.
3. `error.tools.holder_is_single` (中に何かを入れられるものは、数量が1つです。) and `error.mining.bad_amount_unnamed` (ある行：何SCUですか？): the English is very short and the Japanese guesses at what it stands for.
4. `error.op.not_open` (参加を受け付けていません。): "It isn't open" is said of an op that is neither posted nor live.
5. `error.report.pick_window` (リストから時点を選んでください。): the "window" is the moment a report is about.
6. `error.looks.too_deep` (そこまで深い入れ子にはできません) and `error.message.too_big` (船の状態としてあり得る大きさを超えています).
7. The locked strings about your own Actions: `error.actions.not_granted`, `error.crew.is_you`, `error.device.full_includes_actions`, `error.device.plain_http`.
8. `error.prep.ack_not_cant` (確認されるのは「できない」だけです。), which quotes the answer できない.
9. `error.notice.changed_op` and `error.notice.switched_telemetry`, the two longest notices, in the frame above.
10. `error.state.*` and `error.telemetry.*`: they stand in the top bar and before a second sentence (`{message}。{why}`), so they have no 。 of their own.
