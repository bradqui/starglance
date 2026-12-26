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
| Tools | ツール |
| Quarry / Refinery / Market / Requisitions / Ledger (the tools' names) | 採掘場 / 精製所 / マーケット / 調達 / 台帳 |
| session, run (a mining session) | セッション (採掘セッション) |
| records | 記録 |
| job (a refinery job) | ジョブ |
| process / yield / collected | 精製方式 / 収量 / 回収済み |
| ore / refined / material | 鉱石 / 精製済み / 素材 |
| inert (inert material) | 不活性 / 不活性素材 |
| quality | 品質 |
| bag (mining bag) / crate | バッグ / クレート |
| rack / on the rack / stowed / detach | ラック / ラックに装着 / 格納 / 取り外す |
| bag slots | バッグスロット |
| carrier (a ship that only carries bags) | 運搬船 |
| hold (a ship's own) / a station's inventory | 貨物倉 / インベントリ |
| Update contents | 中身を更新 |
| Capture Cargo / screenshot | 貨物キャプチャ / スクリーンショット |
| unload | 荷降ろし |
| your rates / unrated | レート / レートなし |
| list / line | リスト / 行 |
| met (a line you have all of) / counted for a list | 確保済み / リストに計上 |
| stop (a place the plan goes to) / plan | 立ち寄り先 / プラン |
| buy / rent / craft / mine | 購入 / レンタル / クラフト / 採掘 |
| bought / looted / mined | 購入 / 拾得 / 採掘 |
| recipe / blueprint / reputation | レシピ / 設計図 / 評判 |
| shop / price lists | ショップ / 価格表 |
| sold / handed in / used / lost | 売却済み / 納品済み / 使用済み / 喪失 |
| Gone (what left your hands) | 手元にないもの |
| on its way (ore that becomes a material) | 入手見込み |
| entered / assumed / seen in the game | 入力 / 推定 / ゲームで確認 |

The design names (Precision, Holo, Glass, Instrument, Bold) stay in English. Short chips keep their Latin letters where Japanese wouldn't fit (ARM, SRV, SHLD, HP, O2, QT). So do the small tiles in the Market and the Ledger (SHIP, FPS, ARM, ITEM, BAG, CRATE, JOB), SCU, cSCU and aUEC, and a time typed as the refinery terminal writes it (9h 20m).

## Where the game's own Japanese was unclear

- Contract: the game uses ミッション, 任務 and 仕事. This file uses ミッション.
- Quantum: the game uses both 量子 and クアンタム. This file uses 量子.
- Coupled and decoupled: the game has 結合 / 分離 and also デカップルド. This file uses the first pair.
- Hydrogen fuel: the game says プラズマ燃料. This file says 水素燃料.
- Inert material: the game says 未精製素材, the same words it uses for unrefined material. Quarry and the Refinery have to tell the two apart, so this file says 不活性素材 for inert and 未精製 for ore that isn't refined yet.
- Crafting, blueprint, loot and reputation: the game has no Japanese for them yet. This file uses クラフト, 設計図, 拾得 and 評判.
- Hold: the game has 貨物倉, 貨物庫 and 貨物ベイ. This file uses 貨物倉 for a mining ship's own hold.
- Mining bag: the game has no Japanese name for one. This file says バッグ.

## What to read first

1. The trust questions: joining and linking a fleet, Other devices (Actions, guarded actions, Full control), sharing looks, updates, and the notes on what a problem report sends.
2. Game terms against what you see in the game, above all ミッション, 防衛措置, 結合 / 分離 and 戦闘不能.
3. Ops words: 作戦, 枠, 予備, レディチェック, 準備.
4. Tight labels on the real pages: fleet cards, the roster's tags, the Command view's chips, the Power panel, Actions buttons.
5. Spacing: there is no space between Japanese and Latin letters (このPC), only between a label and its value.
6. The tools' names: 採掘場 (Quarry), 精製所 (Refinery), マーケット (Market), 調達 (Requisitions) and 台帳 (Ledger). They stand in the top bar's pick list and inside sentences.
7. 不活性素材 for inert material, where the game's own panel says 未精製素材. If players expect the game's word, change it everywhere, and then 未精製 for unrefined ore needs another word.
8. Tools' words a miner would know better: 荷降ろし (unload), 格納 (stowed), ラックに装着 (on the rack), 運搬船 (carrier), 収量 (yield), 精製方式 (process), 拾得 (looted), 確保済み (met), 立ち寄り先 (stop).
9. What can't be undone in Tools: removing a ship or bags with what's aboard (the sentences that end 採掘した分は、引き続き採掘量に数えられます), starting new records, and switching UEX's price lists on and off.
10. Ages and times: 3日前, 2か月前 beside a price, and 1時間31分 for how long.
