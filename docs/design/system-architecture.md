# Smash Demo システム構成

## 1. 目的と適用範囲

本書は、現在のPython実装のパッケージ構成と、クライアント・共有ゲームロジック・サーバー間の実行時のつながりを記録する。目標だけでなく、現在の配置と未分離の責務も明示する。

ゲームルールの詳細は `game-logic.md`、現在と目標のファイル配置は `directory-structure.md`、オンライン通信の実装仕様は `protocol-specification.md`、今後の分割候補は `game-development-architecture.md` を参照する。

## 2. 現在のパッケージ構成

```text
main.py / server.py                 # 起動口・互換ファサード
  └─ src/smash_demo/
       ├─ client/
       │    ├─ app/                  # 起動、状態、画面入力、試合セッション
       │    ├─ input/                # コントローラー、マウス、文字入力
       │    ├─ net/                  # オンラインクライアント、ロビー変換
       │    ├─ prediction/           # Snapshot適用、予測、補間
       │    └─ presentation/         # フィールド、HUD、メニュー、素材
       ├─ server/
       │    ├─ app/                  # GameServer、CLI、統計
       │    ├─ match/                # 試合管理、入力検証
       │    ├─ net/                  # UDP transport、接続・セッション
       │    ├─ room/                 # ルームとロール
       │    └─ snapshot/             # 状態変換と配信データ生成
       └─ shared/
            ├─ model/                # プレイヤー、ボール、試合状態
            ├─ protocol/             # MessagePack codec、型、検証
            ├─ rules/                # 定数、キャラクター、幾何
            └─ simulation/           # Player、Ball、スキル、ダメージ、CPU
```

ルートの `main.py`、`server.py`、`online_net.py`、`protocol.py`、`game_logic.py`、`server_components.py` は、パッケージ内実装への起動口または互換ファサードである。実装本体として扱うのは `src/smash_demo/` 以下。

## 3. 依存の方向

```text
Client Input ──> Client App ──> Shared Simulation / Rules
                       │                   │
                       ├──> Client Net      └──> Match State
                       ├──> Prediction              │
                       └──> Presentation <──────────┘

Server UDP ──> Server App ──> Room / Match / Snapshot
                                  │
                                  └──> Shared Simulation / Rules
```

- `shared/` は、クライアントとサーバーから利用する状態、ルール、プロトコル、ゲーム処理を置く。
- `client/presentation/` はpygameを使った描画と素材を扱う。共有シミュレーションはpygameに依存しない。
- `server/` はUDP接続、ルーム、入力検証、試合進行、Snapshot生成を担当する。サーバーの起動経路にpygameを必要としない。
- ルートの互換ファサードは内部パッケージへ依存する。パッケージ側からルートファイルへ依存しない。

## 4. 現在の実行フロー

### 4.1 ローカル対戦

1Pのキーボードとコントローラーのスキル割当はクライアント側の `.local/key_bindings.json` に別々に保存する。コントローラーの一時的な接続IDではなく1P用の設定として復元し、2Pの変更は保存しない。このファイルはGit管理対象外であり、オンラインのポーズ中の設定表示に伴う既存の通信とは区別する。

1Pの移動・スキル・ローカル試合の遊び方ガイドはキー設定で変更できる。初期ガイドキーは G。Tab と Esc はメニュー用に予約し、重複するキーを設定した場合は既存の割当と入れ替える。オンラインの共有設定画面は従来のスキル4項目を扱う。

Windowsで `pygame._sdl2` を読み込めない場合は、pygameに付属するSDLのGameController APIを直接使い、同じコントローラー割り当てと入力処理を維持する。

`pygame.mouse` を読み込めない環境では警告を出し、試合中のマウス移動を無効にしてキーボードやコントローラーで操作を続ける。

1. `client/app/runner.py` がpygameと画面ループを起動する。
2. `client/input/` と `client/app/scenes/` が入力を画面操作へ変換し、`client/app/match_factory.py` が試合用エンティティを生成する。
3. `client/app/local_match.py` がローカル試合のPlayer、Ball、CPUを進行させ、`client/app/online_session.py` がオンライン試合を進行させる。
4. `shared/simulation/` のPlayer、Ball、スキル等を使って状態を更新する。
5. `client/presentation/` が状態を描画する。

通常ローカル戦の物理は60Hz固定。実時間の端数を繰り越し、最寄りのtickまで進める。入力は描画ごとに取得する。遅延時は1描画2更新までとし、余分な停止時間を捨てるため処理落ち中は実時間より遅くなる。描画は既定60 FPS、SMASH_FPSで最大240。高FPS時は直近の2状態の位置だけを補間し、100px以上の瞬間移動は補間しない。オンラインとチュートリアルの描画は60 FPS。
通常ローカル戦は3秒かつ事前生成の完了まで待機する。開始前の素材生成は1描画につき1件。ゲーム画面は等倍時に直接転送し、拡縮バッファはサイズ変更時に作り直す。

### 4.2 オンライン対戦

```text
client input
  -> client/app
  -> client/net/online_client.py
  -> UDP + MessagePack
  -> server/net/udp_transport.py
  -> server/app/game_server.py
  -> connection / room / input validation / match management
  -> shared simulation
  -> snapshot builder
  -> UDP Snapshot
  -> client prediction/interpolation
  -> client presentation
```

サーバーは60Hzの試合tickで状態を更新し、勝敗とSnapshotの基準状態を確定する。クライアントは入力意図を送信し、Snapshotを描画状態へ適用する。ローカル予測と補間は応答性と表示のためのクライアント処理である。

### 4.3 現在のオンライン範囲

- オンライン試合は固定スキルの1対1を対象とする。
- ロビーには参加者、オーナー、観戦者、チーム選択、再戦、ポーズ関連の制御がある。
- カードとダブルスはローカルモードとして扱う。
- 通信の詳細なフィールド、再送、ACK、Snapshot形式は `protocol-specification.md` に記載する。

## 5. 権威境界

オンラインではサーバーが試合の確定状態を保持する。

- サーバーが更新・確定するもの：プレイヤーとボールの状態、HP・スタミナ・スキル効果、城ダメージ、勝敗、試合tick。
- クライアントが送るもの：移動入力とスキル操作イベント、ロビー制御要求。
- クライアントが描画するもの：Snapshot由来の状態、ローカル予測、補間、演出。

クライアント側の予測状態をサーバーの確定状態として採用しない。

## 6. 現状の分割状況と次の境界

レイヤー分割と主要パッケージは実装済みだが、一部モジュールには複数の変更理由が残っている。

- `client/app/screen_handlers.py` は複数画面の入力と遷移を扱う。
- `client/presentation/menu_renderer.py` は複数メニューとオーバーレイを描画する。
- `shared/simulation/player_sim.py` と `ball_physics.py` は状態と更新処理を同じモジュールに持つ。
- `shared/simulation/skills.py` は複数のスキル処理を集約し、Hasteは別モジュールにある。
- `shared/rules/constants.py` は複数種類のゲーム定数をまとめている。

これらはすべて分割する前提ではない。機能追加時に独立した変更理由が生じた箇所を `game-development-architecture.md` の判断基準で分ける。

## 7. 移植性について

共有ロジックはpygameから分離されているが、これは現時点でPython実装からUnity/C#へ自動移行できることを意味しない。Unity移植時は、ゲーム単位、浮動小数点差、乱数、tick、状態シリアライズを別途照合し、言語非依存仕様として確定する。

## ローカルカスタムマッチ

ClientAppState はモード別に参加枠の種別・CPUレベルと編成を保持する。参加枠・参加者・CPUレベルを上下で選択する。参加者は1P・2Pを明示し、既存の割り当てと重なる場合は入れ替える。左右の編成は全ページの決定後に確定し、人間が1人以下の編成は1Pが両側を操作する。試合では指定した操作番号を使用する。人間が0人なら同じ試合更新処理で観戦する。

## ローカルランキング計測

ランキングは独立したクライアント画面で、オンライン接続を生成しない。アプリの `ranking.py` がローカルの子プロセスを起動し、`ranking_worker.py` が CPU 並列ワーカーに独立した試合を配布する。`ranking_engine.py` は既存の共有 ExPlayer/Ball を60Hzで更新し、勝敗・HPを共有ロジックから取得する。表示と計算は分離する。ranking_metrics.py の観測用サブクラスは既存の更新処理の結果と物理イベントから試合時間・Break・着弾条件・HP変動などを記録する。集計と画面表示は観測値のみを参照し、旧ログの未計測項目は欠損として扱う。
精密計測は登録キャラ数から全編成、本戦編成数と試合数を自動算出する。9キャラなら252編成の予選と63編成の本戦。速報は同じキャラ構成の最新有効な精密本戦の固定対戦カードから左右各3戦ずつ再計測する。キャラ構成が変われば精密を再実行する。両モードは別の計測IDで履歴を保持し、保存した組み合わせ・乱数シード・試合ログ・集計結果を上書きしない。中断時はログから未完了の試合を再開し、共有ルールの指紋が変更されている場合は混在を避けるため再開を禁止する。

計測倍率は1/2/3/5/10。各基礎対戦カードの追加試行には独立したID・乱数シードを割り当て、全予選試合で本戦選抜を決める。倍率を計測メタデータに保存し、既存ログに倍率がない場合は1として扱う。速報は選択倍率と基準精密の倍率の小さい方を使用し、基準内の対戦カード・シードの同一部分集合を再計測する。キャラ詳細は選択済みの保存データから集計し、相性・相棒は役割別ミラーを除外、編成成績は編成単位の全実測を表示する。
