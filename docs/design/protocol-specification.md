# Smash Demo 通信プロトコル仕様

## 1. 通信方式

現在の通信実装は**UDP + MessagePack**である。クライアントとサーバーは `shared/protocol/codec.py` の共通codecを使い、Snapshot内のプレイヤーとボール状態は固定順序配列に変換して送信する。

理由:

- UDPで移動入力・状態配信を行う。
- 移動・Snapshotは欠落しても次の更新で回復できる。
- JSONよりバイナリサイズを抑えられる。
- PythonとC#/Unityの双方でライブラリが利用可能である。
- SnapshotはMessagePack上の配列化でデータ量を抑える。

制御要求はrequest IDに基づきクライアントが再送し、サーバーは応答をキャッシュして重複処理を抑える。ヘッダーはack/ack_bitsを表現できるが、ack_bitsによる受信窓の信頼制御は現在の送受信経路では使用していない。

通信経路はMessagePackのみを使用する。JSON互換経路やJSONデバッグ変換は現在の実装に含まれない。

## 2. 共通ヘッダー

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `protocol_version` | uint16 | 必須 | 互換性チェック。未対応はerror |
| `type` | uint8 | 必須 | 下表の固定メッセージID |
| `session_id` | uint128またはbyte[16] | 接続確立後必須 | サーバー発行セッション |
| `seq` | uint32 | 必須 | 送信側の連番 |
| `ack` | uint32 | 任意 | 相手から受信した最大連番 |
| `ack_bits` | uint32 | 任意 | 最大から32番号分の受信ビット |
| `server_tick` | uint32 | 任意 | サーバーが発行したtick |
| `request_id` | byte[16] | 制御系必須 | 再送と重複排除 |
| `payload` | map | 型により必須 | メッセージ固有フィールド |

seqは送信方向ごとに進める。overflow時は連続する序列としてラップを許容し、最新判定は窓方式で行う。

実装済みメッセージID:

| ID | 種別 |
|---:|---|
| 1 | `hello` |
| 2 | `welcome` |
| 3 | `room_create` |
| 4 | `room_join` |
| 5 | `room_status` |
| 6 | `role_assign` |
| 7 | `select_players` |
| 8 | `team_submit` |
| 9 | `team_ack` |
| 10 | `match_start` |
| 11 | `input` |
| 12 | `snapshot` |
| 13 | `match_end` |
| 14 | `ping` |
| 15 | `pong` |
| 16 | `heartbeat` |
| 17 | `leave` |
| 18 | `error` |
| 19 | `rematch` |
| 20 | `pause` |
| 21 | `resume` |
| 22 | `pause_key_config` |

## 3. プロトコルバージョン

`protocol_version`はuint16とし、上位8bitをmajor、下位8bitをminorとする。現在の実装値は`2.0`（`0x0200`）。検証時はmajorを照合する。v2ではSnapshot内のプレイヤー・ボール状態を固定順序配列で送信する。

- メジャー変更：フィールド削除、意味変更、必須項目変更、互換性を失うシリアライズ変更。
- マイナー変更：任意フィールドの追加、後方互換可能な追加型。
- クライアントとサーバーが異なるmajorを持つ場合は接続を拒否する。
- 現在のvalidatorは各メッセージの必須フィールドと値の型・範囲を検証する。任意追加フィールドを必須として宣言する仕組みはまだ定義していない。

## 4. メッセージ仕様

### 4.1 接続・切断

#### `hello`

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `client_nonce` | byte[16] | 必須 | クライアントランダム値 |
| `client_name` | string | 任意 | 表示名。長さ上限を設ける |
| `requested_room` | string | 任意 | join時のルームコード |

#### `welcome`

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `session_id` | byte[16] | 必須 | サーバーが割り当てたセッション。共通ヘッダーに存在する場合は同値 |
| `server_tick` | uint32 | 任意 | 接続時tick |
| `heartbeat_interval_ms` | uint32 | 必須 | 推奨heartbeat間隔 |
| `timeout_ms` | uint32 | 必須 | timeout基準 |

#### `heartbeat`

| フィールド | 型 | 必須 | 意味 |
|---|---|---|---|
| `sent_at_ms` | uint64 | 任意 | 計測用。clock同期には使用しない |

#### `leave`

| フィールド | 型 | 必須 | 意味 |
|---|---|---|---|
| `request_id` | byte[16] | 必須 | 再送識別 |
| `reason` | enum | 任意 | intentional/disconnect/user_exit |

### 4.2 ルーム

#### `room_create`

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `request_id` | byte[16] | 必須 | 再送重複排除 |
| `team` | string[3] | 必須 | 初期チーム候補。既知キャラ、重複なし |

#### `room_join`

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `request_id` | byte[16] | 必須 | 再送重複排除 |
| `room_code` | string[6] | 必須 | 半角英数字、現行アルファベット |
| `team` | string[3] | 必須 | 既知キャラ、重複なし |

#### `room_status`

| フィールド | 型 | 必須 | 意味 |
|---|---|---|---|
| `room_id` | string | 必須 | 現行ではroom_code |
| `phase` | enum | 必須 | lobby/team_select/playing/finished |
| `owner_member_id` | uint32 | 必須 | オーナー |
| `self_member_id` | uint32 | 任意（1.1以降） | このセッションに対応する参加者。新クライアントは自身のルーム状態を識別するため必要とする |
| `members` | array | 必須 | member ID、role、ready、in_match |
| `last_result` | string | 任意 | 最新の試合結果 |

`members`の各要素:

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `member_id` | uint32 | 必須 | ルーム内で一意 |
| `display_name` | string | 必須 | 長さ上限を設ける |
| `role` | enum | 必須 | spectator/1p/2p |
| `ready` | bool | 必須 | チーム選択完了状態 |
| `in_match` | bool | 必須 | 現在の試合参加者か |

#### `role_assign`

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `request_id` | byte[16] | 必須 | 制御要求 |
| `member_id` | uint32 | 必須 | 対象参加者 |
| `role` | enum | 必須 | spectator/1p/2p |

サーバーのみオーナー権限で受理する。

#### `select_players`

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `request_id` | byte[16] | 必須 | 制御要求 |
| `member_ids` | uint32[2] | 必須 | 異なる参加者、1P/2P役割と一致 |

#### `rematch`

Payloadに追加フィールドはない。試合終了後、ルーム内の権限をサーバーが検証して再戦を開始する。

#### `pause` / `resume`

Payloadに追加フィールドはない。試合中のポーズ切り替えはルーム内の権限をサーバーが検証する。

#### `pause_key_config`

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `action` | string | 必須 | `open`、`ready`、`update` |
| `keyboard_keys` | string[4] | `open`/`update`時必須 | キー割当 |
| `controller_buttons` | string[4] | `open`/`update`時必須 | コントローラーのボタン割当 |

設定の状態は `room_status` の `pause_key_config_active`、`pause_key_config_ready_member_ids`、`pause_key_config_bindings` で共有する。

### 4.3 チーム・試合

#### `team_submit`

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `request_id` | byte[16] | 必須 | 制御要求 |
| `character_ids` | string[3] | 必須 | 既知キャラ、重複なし |

#### `team_ack`

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `request_id` | byte[16] | 必須 | 対象のteam_submit要求 |
| `accepted` | bool | 必須 | サーバーが受理したか |
| `reason` | enum | 任意 | 拒否時の構造化理由 |

#### `match_start`

| フィールド | 型 | 必須 | 意味 |
|---|---|---|---|
| `match_id` | byte[16] | 必須 | 試合識別 |
| `rule_set_id` | string | 必須 | 固定スキルルール等 |
| `server_tick` | uint32 | 必須 | 初期tick |
| `players` | array | 必須 | 1P/2Pのキャラクター構成 |

#### `match_end`

| フィールド | 型 | 必須 | 意味 |
|---|---|---|---|
| `match_id` | byte[16] | 必須 | 試合識別 |
| `winner` | enum | 必須 | 1p/2p/draw |
| `reason` | enum | 必須 | hp_zero/player_left |
| `server_tick` | uint32 | 必須 | 終了確定tick |

### 4.4 入力

#### `input`

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `input_seq` | uint32 | 必須 | クライアント入力番号 |
| `client_tick` | uint32 | 任意 | クライアントの描画tick |
| `move_x` | float32 | 必須 | 有限値、現行範囲内に正規化 |
| `move_y` | float32 | 必須 | 有限値、現行範囲内に正規化 |
| `skill_events` | array | 任意 | 押下edgeのリスト |

`skill_events`要素:

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `event_seq` | uint32 | 必須 | イベント番号 |
| `slot` | uint8 | 必須 | 0～3 |

サーバーは受信時に座標・HP・ダメージを受け付けない。スキル使用可否はサーバー側で判定する。

### 4.5 Snapshot

#### `snapshot`

| フィールド | 型 | 必須 | 意味・検証 |
|---|---|---|---|
| `match_id` | byte[16] | 必須 | 現在の試合 |
| `server_tick` | uint32 | 必須 | 単調tick |
| `phase` | enum | 必須 | playing/finished |
| `input_ack` | uint32 | 必須 | 最新連続受信input |
| `skill_ack` | uint32 | 必須 | 最新連続処理skill |
| `players` | array[2] | 必須 | プレイヤー状態。Player mapはwire上では固定順序配列 |
| `ball` | map | 必須 | ボール状態。wire上では固定順序配列 |
| `winner` | enum/null | 任意 | 確定勝敗 |

Player状態フィールド（すべて必須。wire上の配列順序はプロトコルバージョン1系で固定）:

| フィールド | 型 | 意味・検証 |
|---|---|---|
| `player_id` | uint8 | 1または2 |
| `side` | enum | left/right |
| `x`, `y`, `vx`, `vy` | float32 | 有限値。速度はゲーム単位/秒 |
| `hp` | float32 | 0～最大HP。継続回復で小数値を保持 |
| `max_hp` | float32 | 0～120。腐食で減少した回復上限 |
| `corrosion_flash` | float32 | 0以上。腐食警告表示の残り時間 |
| `shields` | array of `{amount: float32, remaining: float32}` | amountは非負、remainingは正 |
| `stamina` | float32 | 0～最大値 |
| `break_timer`, `hit_cooldown_timer` | float32 | 0以上 |
| `sp` | float32 | 0～最大ストック分 |
| `sp_flash_timer` | float32 | 0以上 |
| `fixed_team` | string[3] or null | 既知キャラクター、重複なし |
| `slots` | array[4] of string | 現在のスキルスロット |
| `deck` | array of string | カードモードの山札。固定スキルでは空 |
| `slot_cooldowns` | array[3] of float32 | 0以上 |
| `basic_uses` | array[2] of uint8 | 0以上 |
| `skill_cooldown` | float32 | 0以上 |
| `attack_growth` | uint16 | 0以上 |
| `base_speed`, `radius` | float32 | 正の値 |
| `power_timer`, `speed_timer`, `basic_power_timer` | float32 | 0以上 |
| `heal_timer`, `giant_timer`, `haste_mag_timer` | float32 | 0以上 |
| `dash_timer` | float32 | 0以上 |
| `dash_direction` | float32[2] | 有限値 |
| `haste_rift` | float32[2] or null | 有限座標 |
| `haste_slash` | array or null | slash位置、残り時間、hit済み状態。形式を固定スキーマ化する |
| `haste_warp_trail` | array or null | 始点、終点、残り時間。形式を固定スキーマ化する |

Ball状態フィールド（すべて必須。`smash_owner`と`last_touch_pid`はnull可）:

| フィールド | 型 | 意味・検証 |
|---|---|---|
| `x`, `y`, `vx`, `vy` | float32 | 有限値。速度はゲーム単位/秒 |
| `elapsed` | float32 | 0以上 |
| `hit_count` | uint32 | 0以上 |
| `smash_owner` | uint8 or null | player ID 1/2 |
| `last_touch_pid` | uint8 or null | player ID 1/2 |
| `curve_rate`, `spin_elapsed` | float32 | 有限値、spin_elapsedは0以上 |
| `speed_hit_credit` | float32 | 0以上 |
| `smash_mag_bonus` | float32 | 0以上 |
| `haste_boost`, `haste_distance` | float32 | 0以上 |
| `zone_hold_time` | float32[2] | 各側の自陣保持時間 |
| `damage_popups` | float32[4][] | 最大4件。x/y/実ダメージ/経過時間。表示専用 |

### 4.6 ping/pongとエラー

#### `ping`

| フィールド | 型 | 必須 | 意味 |
|---|---|---|---|
| `ping_seq` | uint32 | 必須 | ping識別 |

#### `pong`

| フィールド | 型 | 必須 | 意味 |
|---|---|---|---|
| `ping_seq` | uint32 | 必須 | pingとの一致 |

clock同期を行わず、往復時間のみを測定する。

#### `error`

| フィールド | 型 | 必須 | 意味 |
|---|---|---|---|
| `code` | enum/uint32 | 必須 | `INVALID_MESSAGE`、`UNSUPPORTED_VERSION`、`NOT_AUTHORIZED`、`ROOM_NOT_FOUND`、`ROOM_FULL`、`INVALID_PHASE`、`INVALID_INPUT`等 |
| `request_id` | byte[16] | 任意 | 対象制御要求 |
| `message` | string | 任意 | クライアント表示用短文 |
| `retryable` | bool | 必須 | 再試行可否 |

## 5. 欠落・重複・順序逆転

- `server_tick`が現在より小さいSnapshotは破棄する。
- `input_seq`が古い、または重複なら破棄する。
- `skill_events[].event_seq`は処理済み集合または連続ackで重複を防ぐ。
- `ping_seq`に一致する未処理pingのみRTTに反映する。
- 制御メッセージはrequest IDと結果キャッシュで重複排除する。
- 制御要求の再送は指数的ではなく、初期案として約250ms、500ms、1秒等を段階的に試行する。

## 6. 再送対象

再送するメッセージ:

- hello/welcome
- room_create/join
- role_assign
- select_players
- team_submit
- leave
- 制御応答が来なかった要求

再送しない、または最新値で置き換えるメッセージ:

- input
- snapshot
- ping/pong（単独のpingは再送せず次回pingで測定）
- heartbeat

## 7. パケットサイズとタイムアウト

- アプリケーションpayloadの推奨上限は1200 bytes。
- サーバー受信の現行上限4096 bytesは、移行中の互換上限として維持後、実測に基づき見直す。
- IP payload全体を考慮し、UDP fragmentを避ける。
- SnapshotのPlayer/ Ball状態はキー名の反復を避ける固定順序配列で符号化し、1200 bytes上限を満たす。
- 初期ping間隔は1秒、heartbeat間隔は0.5秒、切断判定は5秒。
- RTT測定はclock同期をせず、アプリケーション処理を含む往復時間を使用する。

## 8. シリアライズ・拡張

共通ヘッダーと通常payloadは文字列キーのMessagePack mapとする。Snapshot内の`players`と`ball`だけは、下記の固定順序の配列で符号化する。配列要素の対応は、Player状態表の列挙順およびBall状態表の列挙順で固定し、欠落値や余分な要素は不正メッセージとして拒否する。

- Player: `player_id, side, x, y, vx, vy, hp, shields, stamina, break_timer, hit_cooldown_timer, sp, sp_flash_timer, fixed_team, slots, deck, slot_cooldowns, basic_uses, skill_cooldown, attack_growth, base_speed, radius, power_timer, speed_timer, basic_power_timer, heal_timer, giant_timer, haste_mag_timer, dash_timer, dash_direction, haste_rift, haste_slash, haste_warp_trail, max_hp, corrosion_flash`
- Ball: `x, y, vx, vy, elapsed, hit_count, smash_owner, last_touch_pid, curve_rate, spin_elapsed, speed_hit_credit, smash_mag_bonus, haste_boost, haste_distance, zone_hold_time, damage_popups`

このSnapshot配列の順序変更や要素追加は互換性を壊すためmajor versionを上げる。Unity/C#側はこの言語非依存の順序をスキーマとして実装する。

拡張方法:

1. 任意フィールドを追加する。
2. 新しい`type`を追加する。
3. 新しい`rule_set_id`を追加する。
4. 不互換変更では`protocol_version`のmajorを上げる。
5. 旧クライアントは未対応majorを明示的エラーとして扱う。

## 9. 配布認証・ゲーム接続認証との連携（計画）

配布・認証基盤の仕様は、以下を参照する。

- `docs/design/distribution/01-architecture.md`
- `docs/design/distribution/02-authentication.md`
- `docs/design/distribution/03-cloud-api-and-database.md`
- `docs/design/distribution/06-security.md`

### 9.1 認証の境界

現行v2.0の`hello`は接続開始とセッション確立のためのメッセージであり、招待済み利用者や登録端末であることを証明しない。

LauncherのHTTPS認証とUDPゲーム接続認証は別々に行う。

将来の構成では、LauncherがWorkersからゲーム接続用トークンを取得し、GameServerが検証に成功した場合にのみゲームセッションを作成する。

Workersはゲーム中のUDP通信を中継せず、GameServerも通常のUDPパケットごとにWorkersへ同期照会しない方針とする。

### 9.2 プロトコル変更方針

ゲーム接続トークンを`hello`の必須項目として追加する場合、現行v2.0との互換性を壊すためmajor version変更が必要となる見込みである。

別の事前認証メッセージを追加する場合も、以下を定義し、互換性評価を行う。

- メッセージID
- セッション確立順序
- 認証失敗時の応答
- 旧版拒否条件

具体的な新major番号やwire schemaは未決定であり、この文書では未実装フィールドを現行v2.0に追加しない。

本番の招待制配布で、認証を迂回できる未認証v2.0接続を残さない。ローカル開発用の例外を設ける場合は、本番環境から確実に分離する。

### 9.3 トークンの安全性に関する必須検討

Ed25519等の署名検証は発行元と改ざんの確認であり、トークン内容の暗号化やリプレイ防止を提供しない。

署名付きbearer tokenを平文UDPで送信するだけの方式は、盗聴した第三者による有効期間内の再利用リスクがある。

実装前に、少なくとも次を確定する。

- issuer、audience、expiry、利用者・端末識別子等のclaim
- nonceまたは一回限りのticketと、その再利用検知方法
- トークンの有効期間と失効情報の反映遅延
- 署名鍵の識別子、公開鍵配布、鍵ローテーション
- UDP上での盗聴・改ざん・再送への対策
- 認証失敗時にセッションやルーム状態を作成しないこと

Launcher用マニフェスト署名鍵とゲーム接続トークン署名鍵は用途を分離し、同一鍵を流用しない。

具体的なtoken schema、署名アルゴリズム、暗号化・MAC方式は未決定であり、実装前にセキュリティ設計と合わせて確定する。