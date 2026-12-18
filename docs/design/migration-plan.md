# Smash Demo 構成改善計画

## 1. 現在地

このリポジトリでは、以前の大きなルートファイルを `src/smash_demo/` の共有ロジック、クライアント、サーバーのパッケージへ分ける構造がすでにある。ルートの `main.py`、`server.py`、`online_net.py`、`protocol.py`、`game_logic.py`、`server_components.py` は互換起動口または互換ファサードとして機能する。

| 領域 | 現在の実装 | 状態 |
|---|---|---|
| 共有ゲームロジック | `shared/model`、`rules`、`simulation` | Player、Ball、スキル等は用途別モジュールへ分割済み。`player_sim.py` と `ball_physics.py` は処理順を保つ更新調整役として残る |
| クライアント | `client/app`、`input`、`net`、`prediction`、`presentation` | 画面入力、描画、試合生成、ローカル更新、オンラインセッションは責務別に分離済み。`match_session.py` は互換ファサード |
| サーバー | `server/app`、`match`、`net`、`room`、`snapshot` | UDP、ルーム、試合、Snapshotの責務ごとのモジュールが存在 |
| プロトコル | `shared/protocol` | UDP + MessagePackのv11.0を使用。JSON互換経路はない |
| テスト | `tests/unit`、`server`、`integration`、`load` | 責務ごとのテスト配置がある |

上記は構造の確認であり、機能の完全性や本番運用準備を意味しない。詳細は各設計書とテスト結果に従う。

## 2. 改善の目的

次の作業は大規模なパッケージ移行ではなく、ゲーム機能を追加・調整するときの変更範囲を狭めることに置く。特に、キャラクターやスキルの追加と、画面単位の変更が局所化されることを目指す。

移動とゲーム挙動の変更を同時に行わない。既存の互換ファサードや起動コマンドは、利用状況を確認しながら段階的に整理する。

## 3. 推奨作業順

### Step 1：画面と入力処理の責務を分ける

- 完了：画面操作を `client/app/scenes/actions.py`、キーボード入力を `keyboard.py`、コントローラー入力を `controller.py` に分けた。既存import向けに `screen_handlers.py` を互換ファサードとして残した。
- 完了：メニュー描画を `client/presentation/ui/` の共通部品、メインメニュー、ロビー、システムオーバーレイへ分けた。`menu_renderer.py` は互換ルーターとして残した。
- 継続：各画面群の内部に独立した変更理由が生じたときだけ、さらに画面単位で分ける。
- 描画と状態遷移の依存方向を保つ。描画側から試合状態を確定しない。
- 変更理由が独立する箇所だけ分割し、共通遷移や共通UIを重複させない。

### Step 2：ゲーム定義を整理する

- 完了：フィールド、Player、Ball、スキル、モード定義を `shared/rules/` の用途別モジュールへ分けた。
- 完了：旧importを保つため `constants.py` と `characters.py` に互換再公開を残した。
- 完了：シミュレーション内部の定数参照を所有するルールモジュールへ切り替えた。
- 継続：新しい定義は値の責務に合うモジュールへ追加し、外部データ化は具体的な要件が出るまで行わない。

### Step 3：スキル処理を整理する

- 完了：共通の発動条件・使用枠・クールダウン・カードスキルを `simulation/skills.py` に置いた。
- 完了：固定キャラクター固有の効果を `simulation/abilities/fixed_skills.py` に分けた。
- 完了：Booomの爆発ダメージ、ノックバック、城ダメージを `simulation/abilities/booom.py` に分け、Ballから能力処理を呼び出す。
- 継続：Haste斬撃計算は既存の `haste.py` に維持し、能力効果をさらに分ける場合は独立した変更理由を確認する。
- 新しいスキルの追加手順を `game-development-architecture.md` に沿って適用する。

### Step 4：Player、Ball、試合更新の境界を整理する

- 調査済み：`Player.update()` はタイマー・状態効果、CPU行動、入力反映、移動と境界制限を順に処理する。CPU行動の実装は `cpu_ai.py` に委譲する。
- 調査済み：`Ball.update()` はポップアップ・腐食タイマーを進めた後、サブステップ内でスピン、Haste効果、壁反射、Player接触を処理する。城へのダメージは接触処理から `damage.py` を呼び出す。
- 調査済み：`damage.py` の勝敗判定はクライアント・サーバーが更新後に共有して使う。ダメージポップアップの数値イベントはBall状態に保存し、表示スタイルは `hud_renderer.py` に分離した。
- 完了：BallとPlayerのオーラ・コア接触応答を `collision.py` に分離し、`Ball._collide_player()` は互換委譲口として維持した。
- 完了：Playerのノックバック・ダッシュ・移動・フィールド制限を `player_movement.py` に分離した。`Player.update()` は入力意図を決めてから委譲し、公開APIと処理順を維持する。
- 完了：シールド、強化、回復、クールダウン、Booomタイマーの進行を `player_timers.py` に分離した。`Player.update()` は同じ処理順でタイマー更新結果を受け取り、後続のCPU判断・スタミナ回復・移動へ渡す。
- 完了：スタミナ消費・回復、Break処理、Ball接触時のSP加算を `player_stamina.py` に分離した。既存の `Player.stamina_cost()` と `consume_stamina()` は委譲口として維持する。
- 完了：HP・シールド・腐食による最大HP変化を `player_health.py` に分離した。既存の `Player` プロパティとメソッドは公開口として維持する。
- 完了：攻撃力、魔力、実効移動速度の派生計算を `player_stats.py` に分離した。既存の `Player.current_atk`、`current_mag`、`current_speed` プロパティを維持する。
- 完了：CPU、キー、スティック、移動オーバーライドから移動意図を作る処理を `player_control.py` に分離した。`Player.update()` の呼び出し形式と、状態更新・スタミナ回復後に意図を決める順序を維持した。
- 完了：低スタミナ時のCPU回避移動を `cpu_ai.py` に集約し、`Player._cpu_conserve_stamina()` は委譲口として維持した。
- 完了：Ball接触時のクールダウンとスタミナコストを `player_stamina.py` にまとめ、`Player.on_ball_hit()` を委譲口として維持した。
- 完了：Hasteブースト状態、斬撃移動、接触、反射・ステアリング適用を `haste.py` にまとめた。`Ball._step_haste_slashes()` とHaste関連メソッドは既存テストの差し替え点を保ちながら委譲する。
- 完了：Smash所有者・MAG状態の発動と解除を `ball_smash.py` に分離した。既存のBallプロパティとメソッドは委譲口として維持する。
- 完了：左右の城側境界反射、攻撃者選択、城ダメージ、Ball効果の解除を `ball_boundaries.py` に分離した。`Ball.update()` は従来のサブステップ順で境界応答を呼び出す。
- 完了：上下壁反射も `ball_boundaries.py` に移した。上下反射はPlayer接触前、左右境界応答はPlayer接触後というサブステップ順を維持した。
- 完了：城側ゾーン滞在時間の蓄積と腐食適用を `zone_corrosion.py` に分離した。`Ball.advance_zone_corrosion()` は既存呼び出し向けの委譲口として残した。
- 完了：`Ball.update()` 冒頭の経過時間、Booomイベント、Aura状態の初期化、Playerの成長由来値を `ball_tick.py` にまとめた。`Ball.update()` はサブステップ更新の調整役を担う。
- 完了：速度正規化、曲線スピン適用、速度とPlayer移動量に基づくサブステップ数を `ball_motion.py` に分離した。衝突・境界処理との順序は `Ball.update()` に維持した。
- 完了：ポップアップ寿命、Booom爆発表示時間、城ダメージクールダウンの進行を `ball_timers.py` にまとめた。tick単位とサブステップ単位それぞれの既存更新位置を保った。
- 完了：ローカル対戦の1フレーム更新を `client/app/local_match.py` に分離した。既存import向けの `match_session.step_local_match` を再公開し、オンラインセッション管理との責務境界を明確にした。
- 完了：試合モード別のPlayer/Ball生成を `client/app/match_factory.py` に分離した。画面とrunnerから直接呼び出し、`match_session.create_match_entities` は互換再公開として維持する。
- 完了：オンライン接続・ロビー進行・Snapshot反映を `client/app/online_session.py` に分離した。画面とrunnerは新しい配置を直接利用し、`match_session.py` は旧API向けの互換ファサードとして維持する。
- 完了：Player.update() と Ball.update() の残る処理を再確認した。これらはタイマー、CPU、入力、移動、サブステップ、衝突、境界応答の処理順を調整する役割で、独立した責務の追加分割は不要と判断した。新しい独立要件が生じるまでは調整役として維持する。
- サーバーとローカル対戦の両方が同じ共有ルールを使う経路を維持する。

### Step 5：互換ファサードの利用状況を確認する

- 確認済み：READMEとテストが `main.py`、`server.py` の起動口を使い、テストが `protocol.py`、`online_net.py`、`game_logic.py` のルート互換APIも参照する。これらは現時点で維持する。
- 完了：キー設定実装を `client/input/key_config.py` に移し、クライアント内部の参照をパッケージ内へ切り替えた。ルート `key_config.py` は互換ファサードとして維持する。
- 完了：パッケージ内部からルートの互換ファイルを参照していないことを確認した。`server_components.py` を含め、リポジトリ内で利用が見つからない互換口も外部利用の可能性を考慮して維持する。
- 将来削除する場合は、起動コマンドとimport互換性を別途確認する。

## 4. 各作業の完了条件

- 変更対象の責務と依存方向を設計書に記録する。
- 移動だけの変更では、既存挙動と公開APIを保つ。
- 旧APIの利用箇所が分かり、必要なら互換委譲が残っている。
- 関連するユニットテスト、統合テスト、起動確認の対象が特定されている。
- 実装後に `directory-structure.md` の現在構成と、必要な関連設計書を更新する。

## 5. 別途検討する項目

- Unity/C#移行時の言語間互換性、数値再現性、tick・乱数仕様
- 公開サーバー向けの認証、暗号化、再接続、レート制限
- カード・ダブルスのオンライン対応範囲
- ゲーム定義の外部ファイル化や編集ツール
- VPS環境での負荷測定と運用目標

これらは現在の構造改善とは別の判断が必要な項目であり、実装済みとして扱わない。
