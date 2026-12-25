# 08 Phase 0：既存コード調査と実装引き継ぎ

## 対象と範囲
`Smash-Game/smash_demo` の `package` ブランチを調査。ゲーム本体・CI/CD・Launcher の実装は行っていない。調査時点のブランチは変動し得るため、着手時に対象コミットを記録する。

## 確認できた事実
- `pyproject.toml`：Python >=3.11、msgpack、client extra に pygame-ce >=2.5。setuptools の src layout。
- `src/smash_demo/client/app/mastery_store.py`：`DEFAULT_PATH` は `__file__` 基準の `.local/mastery.sqlite3`。コンストラクタに path を渡せる。
- 同 `replay.py`：`ROOT` は `.local/replays`。ReplayRecorder に root 引数がある。
- 同 `ranking.py`：`.local/rankings` を既定値とし、`sys.executable -m smash_demo.client.app.ranking_worker` で起動。PYTHONPATH もソース位置から構築。
- 同 `ranking_worker.py`：`ProcessPoolExecutor` と `multiprocessing.freeze_support()` を使用。
- `src/smash_demo/client/input/key_config.py`：既定パス定数は `.local/key_bindings.json`。コンストラクタの settings_path は省略時 None。実際の設定呼び出し経路も実装時に確認する。
- 同 app の `game_version.py`：`importlib.metadata.version('smash-demo')`、見つからない場合 `unknown`。
- `replay_storage.py` は渡された root を使う整理処理を持つ。`profile_exchange.py` はプロフィール入出力を持つ。

## Phase 1：保存先の整理
共通のパス解決モジュールを導入し、ソース実行時は既存 `.local/`、配布版は `%LOCALAPPDATA%\Smash\Data\` を基準とする。既存の引数によるテスト用パス指定を維持する。保存先の決定と保存処理を分離する。

対象は mastery_store、replay、ranking、key_config とそれらの呼び出し元。設定・プロフィール・リプレイ・クリップ・ランキング・交換ファイル・バックアップ・サムネイルを全体検索し、実際の保存先を対応表にしてから変更する。既存ファイル形式は変更しない。開発版 `.local` から配布版への自動移行は行わない。

完了条件：ソース実行時の保存先が従来どおり、配布版の保存先が分離されること。パス解決の単体テストと既存テストを実行し、保存・再読込を確認する。

## Phase 2：パッケージ化
`ranking.py` の通常 Python 起動と凍結版起動を分ける必要がある。配布版のワーカー起動方式は Windows 上で試作・検証してから確定する。ランキングの開始・停止・再開、並列処理、ゲームの重複起動や残留プロセスがないことを確認する。ゲーム版のメタデータ同梱とバージョン表示も検証する。

## 未確認・検証事項
- 保存処理の全呼び出し元、リソース収集対象、配布版での実動作。
- PyInstaller / Python / 依存ライブラリの固定バージョン。
- Windows 実機でのワーカー、オンライン対戦、入力機器、オフライン起動。
- 配布前の専門レビュー、配布範囲と権限、ログ保存期間。
- 設計書のリポジトリ反映とテスト実行。今回の調査では未実施。

## 着手判定
設計上の Phase 0 調査は完了。Phase 1 は上記の呼び出し元調査から開始できる。配布開始の承認や Windows 実機検証の完了を意味しない。
