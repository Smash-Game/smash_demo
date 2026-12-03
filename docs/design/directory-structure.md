# Smash Demo 新ディレクトリ構成案

## 1. 基本方針

新しい構成は、既存ファイルを一度に削除せず段階的に移行できる配置とする。移行中もルートの起動ファイルを維持し、既存のコマンドを保つ。

```text
.
├─ main.py
├─ server.py
├─ online_net.py
├─ server_components.py       # server-side transition components
├─ test_haste.py
├─ README.md
├─ pyproject.toml
├─ src/
│  └─ smash_demo/
│     ├─ shared/
│     ├─ server/
│     └─ client/
├─ tests/
└─ docs/
   └─ design/
```

`pyproject.toml` is proposed; it does not exist in the current repository snapshot. It should define the package and separate optional client dependencies (pygame) from server dependencies (MessagePack). The current implementation records MessagePack in `requirements-server.txt`; the graphical client additionally installs pygame and MessagePack. The client and server use the shared versioned protocol in `protocol.py`.

移行完了後も互換性のためルートラップを残すかは、既存利用者の起動方法を確認した後に決定する。現段階では削除しない。

## 2. Sharedパッケージ

```text
src/smash_demo/shared/
  model/
  rules/
  simulation/
  protocol/
```

### 2.1 `model/`

- 責務：プレイヤー、ボール、試合、ルーム、チーム、スキル状態のデータ型。
- 依存：標準ライブラリのみ。
- 移行元：
  - `main.Player`の状態フィールド
  - `main.Ball`の状態フィールド
  - `server.player_state()` / `server.ball_state()`
  - `main.ONLINE_PLAYER_STATE_FIELDS`
- pygameや通信ライブラリを参照しない。

### 2.2 `rules/`

- 責務：フィールド、HP、スタミナ、クールダウン、ダメージ、キャラクター定義等の現行ルール値。
- 依存：なし、または `model/` の列挙のみ。
- 移行元：
  - `main.py` 冒頭の定数
  - `CHARACTERS`
  - `FIXED_COOLDOWNS`
  - `main.team_is_valid()`
- Unity移行時もこの仕様を言語非依存で共有する。

### 2.3 `simulation/`

- 責務：Player、Ball、Physics、Collision、Skills、GameRules、MatchState。
- 依存：標準ライブラリ、`model/`、`rules/`。
- 移行元：
  - `main.Player`
  - `main.Ball`
  - Hasteスラッシュ関数
  - `main.apply_online_snapshot()`は移行後はクライアントへ移す
- pygame、socket、画像、キー定数を参照しない。

### 2.4 `protocol/`

- 責務：メッセージヘッダー、型、シリアライズ境界、入力・Snapshot、エラーコード。
- 依存：標準ライブラリまたは選定済みのシリアライズライブラリのみ。
- 移行元：
  - `online_net.py` のパケット構造
  - `server.py` の送受信辞書構造
- Python実装ではなく、言語非依存仕様を正とする。

## 3. Serverパッケージ

```text
src/smash_demo/server/
  app/
  net/
  room/
  match/
  snapshot/
```

### 3.1 `app/`

- 責務：サーバー起動、設定、依存注入、終了処理。
- 移行元：`server.py` のCLI引数、Windowsタイマー、メインループ。
- `pygame`をimportしない。

### 3.2 `net/`

- 責務：UDPソケット、受信、送信、メッセージサイズ、接続状態、エラー制御。
- 移行元：`server.py` のsocket/select処理。
- ConnectionManagerを含む。

### 3.3 `room/`

- 責務：ルーム作成・参加、最大人数、オーナー移譲、ロール割当、チーム選択状態。
- 移行元：`server.py` のルーム辞書と関連分岐。
- 現行の8人上限と6文字コードを初期互換値として保持する。

### 3.4 `match/`

- 責務：試合開始・終了、固定tick、入力キュー、検証済み状態更新、勝敗判定。
- 移行元：`server.py` のtick処理、`main.Player.update()`、`main.Ball.update()`。
- GameServer、MatchManager、InputValidatorを配置。

### 3.5 `snapshot/`

- 責務：状態の抽出、tick、ack、送信対象、配信頻度。
- 移行元：`server.py.player_state()`、`server.ball_state()`、Snapshot生成。
- 通信ライブラリに直接依存しない。

## 4. Clientパッケージ

```text
src/smash_demo/client/
  app/
  input/
  net/
  prediction/
  presentation/
```

### 4.1 `app/`

- 責務：画面状態、ロビー、セットアップ、試合、ポーズ、ゲームオーバー。
- 移行元：`main.py.async def main()` 内の状態遷移とメニュー分岐。
- サーバー権威ルールをクライアントで再決定しない。

### 4.2 `input/`

- 責務：キーボード、マウス、コントローラーを共通移動・スキルedgeへ変換。
- 移行元：`main.ControllerManager`、キー入力分岐、マウス処理。
- pygame定数をこの層に限定する。

### 4.3 `net/`

- 責務：UDPソケット、send/poll、バージョン・セッション、ping/pong、再送情報。
- 移行元：`online_net.py`。
- 状態補間とは分離する。

### 4.4 `prediction/`

- 責務：ローカルプレイヤー予測、未ack入力保持、Snapshot適用、補間。
- 移行元：`OnlineClient.pending_inputs`、`predict_online_player()`、`interpolate_online_state()`。
- サーバー状態を権威的な正として扱い、予測は表示・応答性のためだけに使う。

### 4.5 `presentation/`

- 責務：pygameウィンドウ、描画、フォント、画像、アニメーション、サウンド、UI。
- 移行元：`main.py` の描画関数、Hasteエフェクト、状態表示、オーバーレイ。
- モデル更新や勝敗判定を実装しない。

## 5. Tests構成

```text
tests/
  unit/
    simulation/
    rules/
    protocol/
  server/
  integration/
  load/
```

- `test_haste.py`は移行初期は互換テストとして保持し、段階的に `tests/unit/simulation/test_haste.py`へ移す。
- 新旧ルール比較をファイルで表現し、現行挙動の基準として保存する。

## 6. 移行時の互換ポリシー

- ルートの `main.py`、`server.py`、`online_net.py` は移行中の起動・互換ラップとして残す。
- `server.py` のCLI引数 `--host`、`--port`、`--stats`、`--stats-interval`、`--high-resolution-timer` を維持する。
- `main.py` の `--online`、`--server` を維持する。
- 同じ機能を別名で複製せず、移管完了ごとに互換ラップへ委譲する。
- 現行コードを削除するフェーズでは、テスト、起動確認、ロールバック手順を完了してから行う。
