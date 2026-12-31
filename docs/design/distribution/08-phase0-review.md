# 08 Phase 0：既存コード調査と実装引き継ぎ

## 対象と範囲

`Smash-Game/smash_demo` の `package` ブランチを対象に、既存の保存処理と配布時に影響する呼び出し経路を調査した。調査対象のブランチは変動するため、Phase 1 着手時には対象コミット SHA を記録する。

この文書は既存実装の調査記録であり、ゲーム本体・Launcher・CI/CD の実装を行った記録ではない。

## 確認できた事実

### 実行環境・依存関係

- `pyproject.toml` の project version は `0.2.0`。
- Python 要件は `>=3.11`。依存関係は `msgpack>=1.0`、client extra は `pygame-ce>=2.5`。
- 依存関係は下限指定であり、配布ビルド用の完全なバージョン固定はまだない。
- `game_version.py` は `importlib.metadata.version('smash-demo')` からバージョンを取得し、メタデータが見つからない場合は `unknown` を返す。PyInstaller 配布物にメタデータを含める方法と表示値の検証が必要。

### 既存の保存先一覧

| データ | 現在の既定パス・保存方式 | 実装上の確認 |
|---|---|---|
| プロフィール・熟練度・試合履歴・クリップ情報・ローカル設定 | `.local/mastery.sqlite3` | `MasteryStore` が SQLite を管理。DB内に `profile`、`matches`、`clips`、`replay_metadata`、`local_settings` 等を保持 |
| SQLite バックアップ | `.local/mastery.sqlite3.bak` | `mastery_backup.py` が検証・復元・バックアップ置換を担当 |
| リプレイ | `.local/replays/<matchId>.smr` | `ReplayRecorder`、再生、インポート、削除、容量整理が root 引数を共有 |
| リプレイ・プロフィール交換 | `.local/exchange/` | `replay_exchange.py` の `EXCHANGE`。プロフィール／リプレイのエクスポート・インポート画面から参照 |
| リプレイサムネイル | `.local/thumbnails/` | `save_thumbnail()` が `MasteryStore.path.parent / "thumbnails"` に保存 |
| ランキング計測データ | `.local/rankings/` | `RankingSession` が run ごとのディレクトリ、JSON、CSV、worker log 等を保存。今回のパッケージ対象外であり、配布版へは含めない |
| キー・コントローラー設定 | `.local/key_bindings.json` | `runner.py` が `KeyConfig.DEFAULT_SETTINGS_PATH` を明示的に渡して初期化 |
| フレーム時間診断CSV | 相対パス `.local/frame_spikes.csv` | `runner.py` 終了時に保存。絶対パスではなく Working Directory に依存する |

### 呼び出し経路とパス注入

- `runner.py` は `MasteryStore()` を引数なしで生成するため、現状は `DEFAULT_PATH` が使われる。
- `runner.py` は `KeyConfig(pygame_mod, KeyConfig.DEFAULT_SETTINGS_PATH)` を呼び、キー設定パスを明示している。
- リプレイは `app_state.replay_root` が設定されていればそれを使用し、未設定時は `replay.ROOT` にフォールバックする。
- ランキングは `RankingSession` の root 引数で差し替え可能だが、通常起動時の既定値は `DEFAULT_ROOT`。ただし今回の配布パッケージでは CPU 計測・ランキング機能全体を対象外とし、この保存先を配布版へ移行しない。
- `ReplayRecorder`、`replay_storage`、`replay_exchange` は root 引数を受け取れる。既存テストでも一時ディレクトリを渡す方式が使われている。
- `MasteryStore` は DB path を、`KeyConfig` は settings_path を差し替え可能。Phase 1 ではこのテスト容易性を維持する。

### リソース・プロセス

- `ranking.py` は `sys.executable -m smash_demo.client.app.ranking_worker` でワーカーを起動し、ソース位置を `PYTHONPATH` に追加している。`ranking_worker.py` は `multiprocessing.freeze_support()` と `ProcessPoolExecutor` を使用する。
- CPU 計測・ランキングは今回の配布対象外のため、上記ワーカーの PyInstaller frozen 環境での動作検証は今回のパッケージ化要件から除外する。既存ソース実行環境でのコードは変更しない。
- 画像・音声・フォント等のリソース収集対象と、`load_assets` を含む実行時の参照方法は別途調査が必要。

## Phase 1：保存先の整理

共通のパス解決モジュールを導入し、ソース実行時は従来の `.local/`、配布版は `%LOCALAPPDATA%\\Smash\\Data\\` を基準とする。既存のファイル形式は変更せず、保存先の決定と保存処理を分離する。既存の path/root/settings_path 引数によるテスト用パス指定を維持する。

Phase 1 の対象候補は以下。

1. `mastery_store` と `mastery_backup`：DBとバックアップを同じデータ領域で管理する。
2. `replay`、`replay_storage`、`replay_exchange`、`casual_replay`：リプレイ、クリップ、交換ファイル、サムネイルの配置を一貫させる。
3. `ranking`、`ranking_worker`、`ranking_engine`：計測データ、状態JSON、CSV、worker log の保存先を統一する。
4. `key_config`：キー設定の保存先を配布版データ領域へ切り替える。
5. `runner.py`：各パスの組み立て・注入と、相対パスのフレーム診断CSV出力を整理する。

配布版の具体的なサブディレクトリ割り当ては、既存データの用途と保持要件を照合したうえで確定する。現時点で `Data/settings`、`Data/progress`、`Data/replays`、`Data/backups` だけで全データを表現できるとは限らない。ランキング、交換ファイル、サムネイル、診断ログの扱いを含めて Phase 1 の設計で確定する。

開発版 `.local` から配布版への自動移行は行わない。

### Phase 1 完了条件

- ソース実行時の既定保存先が従来どおり維持される。
- 配布版の永続データが `%LOCALAPPDATA%\\Smash\\Data\\` 以下に集約され、ゲーム本体の更新・削除から分離される。
- 全保存経路の呼び出し元と保存先が対応表で追跡できる。
- path/root/settings_path を差し替える既存テストが維持される。
- パス解決の単体テスト、既存テスト、保存・再読込テストを実行する。
- Working Directory に依存する保存処理が残っていないか確認する。

## Phase 2：パッケージ化

- `ranking.py` のワーカー起動を通常 Python 実行と frozen 実行で分ける必要があるかを検証する。方式は Windows 上の試作結果に基づいて決める。
- ランキングの開始・停止・再開、並列処理、異常終了、残留プロセスの有無を確認する。
- `game_version.py` の配布版メタデータと表示値を確認する。
- リソース収集、Working Directory 非依存の読み込み、Launcher 経由と直接起動の両方を確認する。

## 未確認・検証事項

- 保存経路の全体調査は主要な保存モジュールと既知の呼び出し元まで実施。その他の書き込み処理・診断出力がないか、全ソースを対象に最終検索が必要。
- リソース収集対象と `load_assets` を含む実行時パス参照。
- PyInstaller、Python、pygame-ce、msgpack等の配布ビルド用固定バージョン。
- frozen 環境でのランキングワーカー起動方式と Windows 実機動作。
- オンライン対戦、入力機器、オフライン起動の Windows 実機検証。
- R2 の配布対象者・アクセス制御、ビルド保持期間、ログ保存期間・ローテーション、障害時の復旧手順。
- 配布前レビューと配布開始の承認。

## 着手判定

Phase 0 の基本設計と主要な既存保存先の初期調査は完了。Phase 1 の詳細な保存先割り当てと全呼び出し元の確認に進める状態である。これは Phase 1 の実装完了、Windows 実機検証、配布開始の承認を意味しない。
