# Smash Demo サーバー設計

## 1. サーバー責務

サーバーはpygameを使用せず、次の責務を持つ。

- UDP接続の受付とセッション管理
- ルームと参加者の管理
- 入力検証
- 固定tickのゲーム更新
- 勝敗・ダメージ・スキル処理
- Snapshot配信
- 切断・タイムアウト・統計

`server.py` は `src/smash_demo/server/` の実装を起動する互換ファサードである。UDPループとMessagePackのディスパッチは `server/app/game_server.py` にあり、`server_components.py` は分割済みコンポーネントの互換ファサードである。現在のサーバー経路に旧JSON通信処理はない。

この文書は現在のサーバー構造と運用上の責務を記録する。再接続、認証、暗号化など未実装の機能は、現行仕様ではなく今後の検討事項として扱う。

## 2. サーバーコンポーネント

```text
GameServer
  ├─ ConnectionManager
  ├─ RoomManager
  ├─ MatchManager
  │    ├─ MatchState
  │    ├─ InputValidator
  │    └─ MatchSimulation
  └─ SnapshotManager
```

### 2.1 ConnectionManager

- エンドポイントとセッションの紐付け
- セッションID
- 最終受信時刻
- heartbeat/ping
- 切断処理
- 制御メッセージのrequest ID重複排除

現行のendpointをルームに直接紐づける方式は互換移行の一段階として残すが、セッション確立後は接続情報を分離する。

### 2.2 RoomManager

- 6文字ルームコード
- ルームごとの最大8参加者
- オーナー
- participant/member ID
- role：spectator、1P、2P
- team
- ready状態
- active member

現行のルールを維持する。

- 同じroom roleを持つ対象は1Pまたは2Pを切り替えたときにspectatorへ戻る。
- 選択中のプレイヤーを離脱した場合はチーム選択を中断しロビーへ戻る。
- 試合中プレイヤーを離脱した場合は相手の勝利として試合を終了する。
- オーナー離脱時は最小member IDの参加者へオーナー権限を移す。
- 参加者0人でルームを削除する。

### 2.3 MatchManager

- match ID
- server tick
- phase
- team選択完了
- 試合開始・終了
- 終了後のロビー復帰

現行の試合終了遅延約3秒を維持する。

### 2.4 InputValidator

検証項目:

- セッションとルームの一致
- 試合フェーズがPLAYINGであること
- memberが1P/2P権限を持つこと
- input_seqの型と範囲
- moveの型、有限性、範囲
- スキルslotとイベント番号の範囲
- イベント重複
- パケットサイズ

不正な単一フィールドはそのパケットのみ破棄し、サーバー状態を変更しない。重大なセッション不一致やプロトコル違反はエラーを返し、必要に応じて切断する。

### 2.5 SnapshotManager

- サーバー状態をスナップショットへ変換する。
- `server_tick`、`input_ack`、`skill_ack`を付与する。
- 観戦者とプレイヤーで同じ試合状態を配信する。
- 完全Snapshotと将来の差分圧縮を切り替え可能にする。
- 送信レート、送信サイズ、送信エラーを統計する。

### 2.6 GameServer

- 起動引数の解析
- UDPループ
- room tick
- 統計出力
- Windows高分解能タイマーの制御

現行CLIを維持する。

```text
--host
--port
--stats
--stats-interval
--high-resolution-timer
```

## 3. サーバーゲームループ

現行はUDP受信とtick処理を同じイベントループで行う。

### 3.1 受信フェーズ

1. datagramを受信する。
2. メッセージサイズと形式を検証する。
3. 共通ヘッダーとプロトコルversionを検証する。
4. セッション、ルーム、フェーズ、権限を確認する。
5. 制御メッセージはRoomManagerへ、入力はMatchManagerへ渡す。
6. ping/pong、heartbeat、切断要求を処理する。

### 3.2 固定tickフェーズ

サーバー内時刻を基準に、次の順序で進める。

1. `now`を取得し、遅延・時刻ステップを計算する。
2. 切断タイムアウトを処理する。
3. 各ルームでフェーズ別処理を行う。
4. PLAYING中は検証済み入力キューから最新移動を適用する。
5. スキルイベントをイベント番号順に適用する。
6. Playerを更新する。
7. Ballと物理を更新する。
8. 勝敗を判定する。
9. Snapshotを生成して配信する。

移行時は各ルームごとの状態更新を固定時間で行い、サーバー全体のtick時刻が遅れた場合は単一の累積遅延を埋めるか、過度に遅れている場合は再同期する方針を記録する。

## 4. 入力キューとACK

移動には`input_seq`を使用する。

- 新しいseqのみ適用する。
- 古いseqは破棄する。
- `input_ack`は最新または連続受信済みのseqとして返す。
- クライアントはACK済みの予測入力を破棄する。

スキルにはイベント番号を使用する。

- イベント番号より古いイベントは破棄する。
- 重複イベントは無視する。
- `skill_ack`は連続適用済みの範囲を示す。
- skillが無効な状態でも、イベントをack済みとして処理済みにするかはイベント仕様で定義する。

現行実装のように、連続したイベント番号で`ack`を進める方式を初期互換方式とする。

## 5. 切断・タイムアウト

初期値は現行に合わせ、最終受信から約5秒で切断扱いとする。

- lobby/room内：参加者を削除する。
- team select中：そのプレイヤーを戻し、チーム選択を中断してロビーへ戻す。
- playing中：離脱プレイヤー側を敗北とし、相手を勝者にする。
- leavingまたはheartbeat以外の全要求も最終受信時刻を更新するかはメッセージ定義で統一する。

再接続セッション機能は現行にないため、Phase 1では切断後に再参加を新規セッションとして扱う。

## 6. 組み込み統計

現行の統計項目を維持し、分割モジュールから集計する。

- recv packets/bytes
- send packets/bytes
- send errors
- tick平均・最大時間
- 16.7msを超えるlate tick数
- 最大lag
- active room数

ログは定期集計のみとし、パケットごとの高頻度出力を行わない。

## 7. 配布認証との連携（計画）

配布システムの全体構成、Launcher認証、ゲーム接続トークンの発行案は、以下の設計書を正とする。

- `docs/design/distribution/01-architecture.md`
- `docs/design/distribution/02-authentication.md`
- `docs/design/distribution/03-cloud-api-and-database.md`
- `docs/design/distribution/06-security.md`

### 7.1 責務境界

- Cloudflare WorkersはHTTPSによるLauncher認証、端末状態確認、ゲーム接続トークン発行を担当する。
- さくらVPS上のGameServerはUDPゲーム通信、ゲームセッション、ルーム、試合状態を担当する。
- Workersをゲーム中のUDPパケット中継や、各UDPパケットごとの同期API照会に使用しない。
- Launcherで認証済みであることだけでは、GameServerへの接続認証が完了したとは扱わない。

### 7.2 将来の接続処理

ゲーム接続トークンの検証を導入する場合、GameServerはセッションを作成する前に認証を完了させる。

検証対象には少なくとも以下を含める。

- 署名
- 発行者
- 対象サーバー
- 有効期限
- 端末・利用者との紐付け
- nonce等の再利用防止情報

具体的なclaim、署名形式、失効情報の鮮度、リプレイ防止方式は未決定であり、実装前に確定する。

署名検証だけではトークンの秘匿性やリプレイ防止は得られない。トークンをUDPで送る場合の盗聴・再送リスクを解決せずに、本番の認証方式として採用してはならない。

### 7.3 現行実装との互換性

現行プロトコルv2.0の`hello`は接続開始のためのメッセージであり、利用者・端末の認証を行わない。

認証を必須化する際に`hello`へ必須フィールドを追加する、または事前認証メッセージを導入する変更は、互換性を壊す可能性がある。

プロトコルのmajor version変更を含め、旧クライアントの拒否と移行方法を決めてから実装する。

認証機能は現在未実装であり、本節は将来方針である。