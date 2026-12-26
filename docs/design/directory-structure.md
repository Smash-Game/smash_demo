# Smash Demo ディレクトリ構成

## 1. 方針

本書は、現在の実装配置と段階的な目標配置を区別して記録する。現在の構成をそのまま正確に記載し、目標はゲーム機能を追加しやすくするための責務分割案として扱う。

- 既存の起動方法とゲーム挙動を保ちながら、変更単位ごとに移行する。
- ファイルを細かくする目的は、機能の変更箇所と依存関係を明確にすること。
- サーバーの境界は `server-architecture.md`、ゲームルールの内容は `game-logic.md`、レイヤー間の依存は `game-development-architecture.md` を参照する。

## 2. 現在の構成

以下は実装済みの主なファイルである。`__pycache__` と生成済みのパッケージ情報は省略している。

```text
.
├─ main.py                         # クライアント互換起動口
├─ server.py                       # サーバー互換起動口
├─ online_net.py                   # クライアント通信互換ファサード
├─ protocol.py                     # プロトコル互換ファサード
├─ game_logic.py                   # 共有ゲームロジック互換ファサード
├─ key_config.py                   # キー設定の互換ファサード
├─ server_components.py            # サーバー部品の互換API
├─ pyproject.toml                  # パッケージと依存関係
├─ src/smash_demo/
│  ├─ client/
│  │  ├─ app/
│  │  │  ├─ runner.py
│  │  │  ├─ state.py
│  │  │  ├─ local_match.py
│  │  │  ├─ match_factory.py
│  │  │  ├─ match_session.py
│  │  │  ├─ mastery.py              # ローカル熟練度の純粋計算
│  │  │  ├─ mastery_store.py        # プロフィールと熟練度のSQLite保存
│  │  │  ├─ rated_match.py          # レート戦と保存層の接続
│  │  │  ├─ mypage.py               # マイページの状態とデータ取得
│  │  │  ├─ replay.py               # レート戦の状態記録と再生
│  │  │  ├─ mastery_backup.py       # SQLiteバックアップと復元
│  │  │  ├─ mastery_statistics.py   # 保存済み履歴の集計
│  │  │  ├─ highlights.py           # ハイライト候補と閾値
│  │  │  ├─ replay_storage.py       # リプレイ容量・保護管理
│  │  │  ├─ replay_exchange.py      # リプレイ・クリップの交換
│  │  │  ├─ profile_exchange.py     # プロフィールの検証・交換
│  │  │  ├─ online_session.py
│  │  │  ├─ screen_handlers.py       # 互換ファサード
│  │  │  └─ scenes/
│  │  │     ├─ actions.py            # 画面遷移・メニュー・ポーズ・結果操作
│  │  │     ├─ keyboard.py           # キーボードイベント処理
│  │  │     └─ controller.py         # コントローラーイベント処理
│  │  ├─ input/
│  │  │  ├─ controller.py
│  │  │  ├─ sdl_controller.py        # Windowsでpygame._sdl2を使えない場合のSDL入力
│  │  │  ├─ key_config.py
│  │  │  ├─ local_input.py
│  │  │  └─ text_input.py
│  │  ├─ net/
│  │  │  ├─ online_client.py
│  │  │  └─ lobby_mapper.py
│  │  ├─ prediction/
│  │  │  ├─ interpolator.py
│  │  │  └─ reconciler.py
│  │  └─ presentation/
│  │     ├─ effects.py             # 試合状態に応じた視覚エフェクト
│  │     ├─ field_renderer.py
│  │     ├─ hud_renderer.py
│  │     ├─ menu_renderer.py         # 画面状態から描画先を選ぶ互換ルーター
│  │     ├─ theme.py
│  │     └─ ui/
│  │        ├─ menu_common.py        # 共通描画部品、遊び方パネル
│  │        ├─ main_menu.py          # 名前、タイトル、編成画面
│  │        ├─ lobby.py              # ルーム・ロビー画面
│  │        └─ system_overlays.py    # ヘルプ、設定、ポーズ、結果
│  ├─ server/
│  │  ├─ app/
│  │  │  ├─ cli.py
│  │  │  ├─ game_server.py
│  │  │  └─ stats.py
│  │  ├─ match/
│  │  │  ├─ input_validator.py
│  │  │  └─ match_manager.py
│  │  ├─ net/
│  │  │  ├─ connection.py
│  │  │  └─ udp_transport.py
│  │  ├─ room/
│  │  │  └─ room_manager.py
│  │  └─ snapshot/
│  │     └─ snapshot_builder.py
│  └─ shared/
│     ├─ model/
│     │  ├─ player_state.py
│     │  ├─ ball_state.py
│     │  └─ match_state.py
│     ├─ protocol/
│     │  ├─ types.py
│     │  ├─ validators.py
│     │  └─ codec.py
│     ├─ rules/
│     │  ├─ field.py
│     │  ├─ player.py
│     │  ├─ ball.py
│     │  ├─ skills.py
│     │  ├─ modes.py
│     │  ├─ constants.py             # 互換ファサード
│     │  ├─ characters.py
│     │  └─ geometry.py
│     └─ simulation/
│        ├─ player_sim.py
│        ├─ player_movement.py
│        ├─ player_timers.py
│        ├─ player_stamina.py
│        ├─ player_health.py
│        ├─ player_stats.py
│        ├─ player_control.py
│        ├─ ball_physics.py
│        ├─ ball_tick.py
│        ├─ ball_motion.py
│        ├─ ball_timers.py
│        ├─ ball_smash.py
│        ├─ ball_boundaries.py
│        ├─ zone_corrosion.py
│        ├─ collision.py
│        ├─ skills.py
│        ├─ abilities/
│        │  ├─ fixed_skills.py
│        │  ├─ cards.py
│        │  ├─ power.py
│        │  ├─ rainbless.py
│        │  ├─ speed.py
│        │  ├─ giant.py
│        │  ├─ haste.py
│        │  └─ booom.py
│        ├─ damage.py
│        ├─ cpu_ex/                  # 固定シングルスLv1〜3・5の予測・入力判断
│        └─ cpu_ai.py
├─ tests/
│  ├─ unit/
│  │  ├─ client/                    # menu input、online gameover
│  │  ├─ protocol/                  # protocol
│  │  ├─ rules/                     # geometry
│  │  └─ simulation/                # corrosion、damage popups、Haste
│  ├─ server/                       # headless、server components
│  ├─ integration/                  # online net、server protocol、username/lobby
│  └─ load/
└─ docs/design/                     # system、server、protocol、game、migration設計
```

`pyproject.toml` は存在し、標準依存にMessagePack、任意の `client` 依存にpygame-ceを定義している。`requirements-server.txt` は既存のサーバー用インストール手順との互換ファイルとして残っている。

## 3. 現在から目標への対応

| 現在 | 現状の責務 | 目標・扱い |
|---|---|---|
| `shared/rules/constants.py` | 分割後の定義を再公開する互換ファサード | 新規コードは `field.py`、`player.py`、`ball.py`、`skills/`、`modes.py` から所有する定義を直接importする |
| `shared/rules/field.py`、`player.py`、`ball.py` | フィールド、Player、Ballの基礎値と物理値 | 所有責務ごとの定義モジュールとして使用する |
| `shared/rules/skills/`、`modes.py` | スキル定数とモード固有値 | スキル定数はキャラクター別、共通値は `common.py` に置き、`skills` パッケージからも公開する |
| `shared/rules/characters.py` | キャラクターID、個別の基本戦闘ステータス、チーム編成検証。既存互換のためクールダウン・カード一覧も再公開 | 固定クールダウンとカード種類の定義元は `skills/common.py` とする |
| `shared/simulation/player_sim.py`、`player_control.py`、`player_movement.py`、`player_timers.py`、`player_stamina.py`、`player_health.py`、`player_stats.py` | Player状態更新、入力源から移動意図を生成、移動適用、時間効果、スタミナ、HP、派生ステータス | 制御入力、移動、タイマー、スタミナ・接触時コスト、HP、戦闘ステータス計算は専用モジュールへ分離済み。Playerの公開APIは維持する |
| `shared/simulation/ball_physics.py`、`ball_tick.py`、`ball_motion.py`、`ball_timers.py`、`ball_smash.py`、`ball_boundaries.py`、`zone_corrosion.py`、`collision.py` | Ball状態、tick準備、移動計算、時間効果、Smash、境界、腐食、Player接触 | tick準備は `ball_tick.py`、移動計算は `ball_motion.py`、タイマーは `ball_timers.py`、Smash状態は `ball_smash.py`、境界は `ball_boundaries.py`、腐食は `zone_corrosion.py`、Player接触は `collision.py` に分離済み |
| `shared/simulation/skills.py`、`shared/simulation/abilities/` | 共通発動・クールダウンとスキル別効果 | 固定スキルの振り分けは `fixed_skills.py`、カード処理は `cards.py`、各キャラクターの効果は個別モジュールに置く |
| `shared/simulation/abilities/haste.py` | Hasteスキル効果、ブースト状態、斬撃計算、サブステップ中の状態進行・ヒット適用 | `abilities/` 配下に統合 |
| `shared/simulation/damage.py` | 城ダメージ計算と勝敗判定。ポップアップ数値イベントもBall状態へ記録 | 表示上の色・サイズは `client/presentation/hud_renderer.py` に置く |
| `shared/simulation/cpu_ai.py` | CPUの行動意図、陣形、スキル、低スタミナ時の回避 | CPU固有の判断を集約し、Player側の既存メソッドは委譲口として維持する |
| `client/app/screen_handlers.py`、`client/app/scenes/` | `screen_handlers.py` は互換ファサード。画面操作は `actions.py`、入力イベントは `keyboard.py` と `controller.py` に分割済み | タイトル、セットアップ、ロビー、ポーズ、結果などの画面固有処理へ分ける場合は、独立した変更理由を確認してから行う |
| `client/presentation/menu_renderer.py`、`client/presentation/ui/` | `menu_renderer.py` がルーターと互換入口を持ち、描画は共通部品、メインメニュー、ロビー、システムオーバーレイへ分割済み | 各グループ内で独立した変更理由が出た場合に限り、さらに画面別へ分ける |
| `client/presentation/field_renderer.py`、`effects.py`、`hud_renderer.py` | 試合フィールド、状態に応じたエフェクト、HUD描画 | エフェクトは表示専用で、試合状態の確定や通信には関与しない |
| `client/app/local_match.py` | ローカル対戦の1フレーム更新、勝敗反映 | `runner.py` から呼び出す。共有Player/Ball更新後のローカル試合状態を管理する |
| `client/app/match_factory.py` | ローカル・オンライン試合で使うPlayer/Ballとフィールド形状の生成 | 試合モード設定から初期エンティティを構成する |
| `client/app/online_session.py` | オンライン接続、ロビー進行、Snapshot適用と予測更新 | 画面操作とrunnerから呼び出すオンライン試合のアプリケーション層 |
| `client/app/match_session.py` | 試合処理の互換ファサード | `match_factory`、`local_match`、`online_session` の既存importを再公開する |
| `client/input/key_config.py` | キーボードとコントローラーのスキル割当設定 | `client.input` パッケージから公開する。ルートの `key_config.py` は旧import向けに再公開する |
| `server/app/game_server.py` | サーバー起動後のオーケストレーション | サーバー設計書に従う。クライアント構造変更とは別の移行単位として扱う |
| ルート互換ファイル | 既存起動・import API | パッケージ実装への薄い委譲口として維持し、参照がなくなった場合のみ整理を検討する |

この表の「目標」は配置を決め打ちするものではない。分割前に実際の呼び出し関係と責務を確認し、独立性のないファイル分割は避ける。

## 4. ゲーム開発向け目標配置案

```text
src/smash_demo/
  shared/
    model/
    rules/
      field.py
      characters.py
      skills.py
      modes.py
    simulation/
      player/                    # Player更新と状態処理
      ball/                      # Ball状態と物理
      systems/                   # 衝突、ダメージ、勝敗、試合進行
      abilities/                 # スキルの効果処理
      cpu/                       # CPUの行動意図
    protocol/
  client/
    app/
      scenes/                    # タイトル、セットアップ、試合、結果等
    input/
    net/
    prediction/
    presentation/
      rendering/
      ui/
      animation/
      audio/
      assets/
  server/
    app/
    match/
    net/
    room/
    snapshot/
```

目標配置に含めたディレクトリは、対応する実装が分かれる段階で作る。将来のためだけに空のパッケージや空ファイルを先に作らない。

## 5. 推奨する移行順

1. **ゲーム画面の責務整理**：`screen_handlers.py` と `menu_renderer.py` の画面別の処理を一覧化する。状態遷移と描画を混ぜずに分ける。
2. **定義データの整理**：キャラクター、スキル、モードの定義値がどこにあるかを整理する。挙動を変えずに参照元を集約する。
3. **能力処理の整理**：共通スキル発動処理と能力固有効果を分け、新しい能力追加時に変更が限定されるようにする。
4. **物理・状態更新の整理**：PlayerとBallの更新処理を、衝突、ダメージ、状態効果などの責務に応じて分ける。
5. **表示リソースの整理**：描画、UI、アニメーション、音、素材読み込みが独立した変更単位になった段階で配置する。

各段階で、旧APIを使う箇所、公開API、関連する仕様書を確認してから移行する。移動とゲーム挙動の変更は別々の作業として記録する。

## 6. テスト構成

```text
tests/
  unit/
    client/
    protocol/
    rules/
    simulation/
  server/
  integration/
  load/
```

現在のHaste単体テストは `tests/unit/simulation/test_haste.py` にある。テストは対象コードの責務に対応する配置を基本とし、オンライン通信やクライアント・サーバー間の連携は統合テストに置く。

## 7. 互換性と更新ルール

- `main.py` と `server.py` の起動コマンドを維持する。
- ルートの `online_net.py`、`protocol.py`、`game_logic.py`、`server_components.py` は、利用中の互換APIがある間はパッケージへ委譲する。
- 分割時は関連する `game-development-architecture.md`、`game-logic.md`、`migration-plan.md` も必要に応じて更新する。
- 移行完了後は本節の「現在の構成」を実装に合わせて更新し、目標案とのずれを残さない。

### ランキング・アナリティクス

- `client/app/ranking.py`: ローカル計測の画面状態、子プロセス管理、履歴。
- `client/app/ranking_engine.py`: 対戦カード選抜、共有シミュレーション呼び出し、集計・CSV出力。
- `client/app/ranking_metrics.py`: 共有物理処理の読み取り専用観測、詳細分析、試合別・イベント別CSV。
- `client/app/ranking_character.py`: 履歴データからキャラ別相性・編成・同時採用を集計。
- `client/app/ranking_worker.py`: 並列計測、チェックポイント、完了結果の永続化。
- `client/presentation/ui/ranking.py`: ランキング、役割別分析、相性表、詳細分析、絞り込み・並べ替え、試合・計測履歴の描画。
- `.local/rankings/`: Git管理外のローカル計測データ。サーバーには送信しない。

- チュートリアルの独立した比較試合生成: `client/app/tutorial_demo.py`。比較用ゲーム画面と指標の描画: `client/presentation/ui/tutorial_demo.py`。
