# 08 Phase 0：既存コード調査と実装引き継ぎ

## 対象と範囲

`Smash-Game/smash_demo` の `package` ブランチを対象に、既存の保存処理と配布時に影響する呼び出し経路を調査した。調査対象のブランチは変動するため、Phase 1 着手時には対象コミット SHA を記録する。

この文書は既存実装の調査記録であり、ゲーム本体・Launcher・CI/CD の実装を行った記録ではない。

## 確認できた事実

### 実行環境・依存関係

- `pyproject.toml` の project version は `0.2.0`。
- Python 要件は `>=3.11`。依存関係は `msgpack>=1.0`、client extra は `pygame-ce>=2.5`。
- `pyproject.toml` は `msgpack>=1.0`、`requirements-server.txt` は `msgpack>=1.0,<2.0` を指定しており、依存制約に不一致がある。配布・サーバー双方の互換範囲を `>=1.0,<2.0` に統一する方針とした。
- `pygame-ce>=2.5` は client extra に定義され、Python import 名は `pygame`。配布時は `pygame-ce` をインストールし、別 distribution の `pygame` を誤って追加しない。
- 現在の依存定義は下限指定で、配布ビルド用 lock file、PyInstaller、`pyinstaller-hooks-contrib` の固定はない。Windows x64 / Python 3.11 向けに pip-tools とハッシュ付き lock file を導入する方針を `03-packaging.md` に確定した。固定値は Windows ビルド検証後に確定する。
- `game_version.py` は `importlib.metadata.version('smash-demo')` からバージョンを取得し、メタデータが見つからない場合は `unknown` を返す。リポジトリには `src/smash_demo.egg-info/PKG-INFO` があり、`0.2.0` と `msgpack` / `pygame-ce` の metadata を確認できる。ただし frozen 配布物へ自動収録されるとは限らないため、`.spec` で `copy_metadata('smash-demo')` を使う方針とし、frozen 実行で `0.2.0` が返ることを検証条件にする。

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
| フレーム時間診断CSV | 相対パス `.local/frame_spikes.csv` | `runner.py` 終了時に保存。Working Directory に依存する。配布版では `Logs/Diagnostics/frame_spikes.csv` へ切り替える案 |

### 呼び出し経路とパス注入

- `runner.py` は `MasteryStore()` を引数なしで生成するため、現状は `DEFAULT_PATH` が使われる。
- `runner.py` は `KeyConfig(pygame_mod, KeyConfig.DEFAULT_SETTINGS_PATH)` を呼び、キー設定パスを明示している。
- `src/smash_demo/client/presentation/theme.py` の `load_image_or_none()` と `setup_fonts()` は `assets/` を Working Directory 相対で参照する。画像ファイル名は `p1.png`、`p2.png`、`ball.png`、`smash.png`、`card_heal.png`、`card_power.png`、`card_speed.png`、`card_smash.png`。カスタムフォントは `font.ttf`。
- package、main、cardmode の各ブランチの再帰 Git tree で画像・フォント・音声等のバイナリアセットは1件も確認できない。src/smash_demo.egg-info/SOURCES.txt にもアセットは列挙されず、pyproject.toml に package-data / data-files 設定もない。`.gitignore` に assets/ の除外指定はなく、`.gitmodules` も存在しない。したがって、Git submodule や通常の ignore 設定で管理されていることは確認できず、別途配置・生成されている可能性は残るが、その入手経路は未確認。PyInstaller の収集以前に、配布対象アセットの所在・入手方法を確定する必要がある。
- `runner.py` は `Spikes.save(".local/frame_spikes.csv")` を呼ぶため、Working Directory が配布時の起動方法で変わると保存先も変わる。配布版ではログパスを明示的に注入する必要がある。
- リプレイは `app_state.replay_root` が設定されていればそれを使用し、未設定時は `replay.ROOT` にフォールバックする。
- ランキングは `RankingSession` の root 引数で差し替え可能だが、通常起動時の既定値は `DEFAULT_ROOT`。ただし今回の配布パッケージでは CPU 計測・ランキング機能全体を対象外とし、この保存先を配布版へ移行しない。
- `ReplayRecorder`、`replay_storage`、`replay_exchange` は root 引数を受け取れる。既存テストでも一時ディレクトリを渡す方式が使われている。
- `mypage.py` と `casual_replay.py` は `app.replay_root` / `app.exchange_root` が設定されていれば利用するが、現行 `runner.py` はこれらを初期化していない。未設定時は `replay.ROOT` / `replay_exchange.EXCHANGE` にフォールバックするため、配布版パスを使うには起動時の明示的な注入が必要。
- `runner.py` はゲームオーバー後のサムネイル生成で `app_state.mastery_store.path.parent` を `save_thumbnail()` に渡す。したがって現行の呼び出し経路ではサムネイルは DB 親ディレクトリ配下に保存される。配布版では `Data/replays/thumbnails/` を採用し、`thumbnail_root` を独立して注入する設計とする。
- `MasteryStore` は DB path を、`KeyConfig` は settings_path を差し替え可能。Phase 1 ではこのテスト容易性を維持する。

### ファイル書き込み・一時ファイル監査

- 永続データの主要な書き込み処理として、`MasteryStore` / `mastery_backup`（SQLite DB・`.bak`・復旧／退避ファイル）、`profile_exchange`（プロフィールのエクスポート・インポート一時ファイル）、`replay`（`.smr` と `.tmp`）、`replay_storage`（サムネイル PNG・削除・容量整理）、`replay_exchange`（リプレイ／クリップの交換ファイル）、`key_config`（JSON 設定）、`pacing`（診断 CSV）を確認した。
- `ranking.py` / `ranking_worker.py` は `worker.log`、`matches.jsonl` 等を生成するが、CPU 計測・ランキング機能全体が今回の配布対象外のため、配布版の永続データには含めない。
- 調査したサーバー側の `stats.py` は統計を標準出力へ出力し、ファイルへの永続化処理は確認できなかった。通常の `logging` 利用は存在するが、対象ソース内にファイル handler の設定は確認できていない。
- 一時ファイルには SQLite バックアップの `.tmp-<UUID>` / `.restore-<UUID>`、プロフィールの `.import-*`、リプレイの `.tmp`、クリップインポートの `.import-<UUID>`、サムネイルの `.tmp.png` がある。正常終了時は処理内で削除・置換されるが、異常終了時に残る可能性がある。
- プロフィールインポートの `.before-import-*` と破損復旧時の `.corrupt-*` は意図的な復旧用退避ファイルであり、自動削除されない。07 で自動削除を行わず、将来の管理 UI でユーザーが明示削除する方針を採用した。一時ファイルは初期リリースでは自動削除せず、残存を診断対象とする。
- `MasteryStore` は `PRAGMA synchronous=FULL` を設定する。`mastery_backup.open_checked()` は `-journal`、`-wal`、`-shm` の存在時に自動復元を拒否する。DB の一時ジャーナル等は SQLite 管理下の一時生成物として扱う必要がある。

### リソース・プロセス

- `ranking.py` は `sys.executable -m smash_demo.client.app.ranking_worker` でワーカーを起動し、ソース位置を `PYTHONPATH` に追加している。`ranking_worker.py` は `multiprocessing.freeze_support()` と `ProcessPoolExecutor` を使用する。
- CPU 計測・ランキングは今回の配布対象外のため、上記ワーカーの PyInstaller frozen 環境での動作検証は今回のパッケージ化要件から除外する。既存ソース実行環境でのコードは変更しない。
- 画像・音声・フォント等のリソース収集対象は未確定。現時点でコード上の画像8ファイルと `font.ttf` の参照は確認できたが、Git tree 内に実体がなく、音声アセットの参照も今回の確認範囲では特定できていない。

### 追加の静的ソース走査

- `package` の Git tree に含まれる Python ファイル一覧を取得し、テスト以外の起動・クライアント・サーバー・共有ロジックを中心に追加走査した。対象にはトップレベルの起動／互換モジュール、client app の match/session/state/tutorial 系、input、presentation renderer/UI、server app/net/room/match、shared protocol 等を含む。
- 追加走査で新たに確認した永続化経路は `src/smash_demo/client/input/key_config.py` の設定 JSON 保存（親ディレクトリ作成、テンポラリ書き込み、replace）であり、既存の `key_config` 調査対象と一致した。
- `src/smash_demo/client/app/pacing.py` の診断 CSV、`profile_exchange.py` の SQLite 読み取り・プロフィールインポート／エクスポート、`replay.py`／`replay_exchange.py`／`replay_storage.py` のリプレイ・交換ファイル・サムネイル保存も再確認し、既存の保存先一覧と一致した。
- 追加走査した server app/net/room/match、client UI、scene/action、renderer、shared protocol の範囲では、独立したファイル永続化・DB保存経路は新たに確認できなかった。`remove`、`replace`、`copy` 等の文字列は辞書・リスト操作や接続管理など非ファイル操作の一致も含むため、単純な文字列一致だけで保存処理とは判定していない。
- この走査は主要ファイル群の静的確認であり、全 Python ファイルの全構文パターン・動的 import・外部ライブラリ内部の書き込みまで保証するものではない。特に `Path.open`、`io.open`、`tempfile`、画像・音声ライブラリの保存API、Working Directory 相対パス、実行時にのみ通る分岐は追加確認が必要。網羅監査完了とは扱わない。

### 実行時パス・パッケージ構成の追加確認

- `src/smash_demo/client/presentation/theme.py` は画像・フォントを `assets/<filename>` の相対パスで参照する。`runner.py` は起動時に `load_assets()` を呼び出すため、配布版では Working Directory に依存しないリソース解決が必要。リポジトリの `package` ブランチの再帰 Git tree では `assets/` と参照対象ファイルを確認できず、アセットの実体・取得元・ライセンスは未解決のまま。
- `src/smash_demo/client/app/runner.py` は `spikes.save('.local/frame_spikes.csv')` を呼び出す。`pacing.py` は渡されたパスをそのまま `Path` として扱い、親ディレクトリを作成して書き込むため、この出力先は Working Directory 相対。配布版での `Logs/Diagnostics/frame_spikes.csv` への注入・切替方法は設計事項として残る。
- `mastery_store.py` のDB既定パスは `Path(__file__).resolve()` 起点の `.local/mastery.sqlite3`、`replay.py` の既定ルートも `__file__` 起点。一方、上記アセットと診断CSVは相対パスであり、パス解決方式が混在している。
- `game_version.py` は `importlib.metadata.version('smash-demo')` を利用する。PyInstaller配布時にパッケージメタデータが収録されない場合 `unknown` になる可能性があるため、ビルド成果物での metadata 収録・バージョン表示を確認する必要がある。
- `package` ブランチの再帰 Git tree で確認できるビルド定義ファイルは `pyproject.toml` のみで、PyInstaller `.spec` ファイルは確認できなかった。したがって `.spec` は現時点で既存実装として扱わず、配布ビルド設計で新規に定義する対象とする。
- 追加で確認した shared protocol/rules/simulation および abilities の主要モジュールには、ファイル書き込み・DB接続・ログファイル出力に該当する処理は見つからなかった。これは確認対象の静的コード範囲に限る。

### Sharedロジック・残余モジュールの追加走査

- `package` ブランチの再帰 Git tree で確認した非テスト Python ファイルは167件。前段で確認した主要モジュールに加え、残余の client prediction、shared model、rules/skills、simulation/abilities、simulation/cpu_ex、player simulation 系を blob 単位で追加走査した。
- 今回の残余モジュール走査では、ファイル書き込み、SQLite接続、CSV出力、ログファイル出力、Working Directory変更、`assets/` や `.local` への直接参照に該当する処理は確認できなかった。文字列一致した `remove`／`replace`／`copy` はリスト操作や dataclass 更新などの非ファイル操作であった。
- `shared/simulation/cpu_ex` はゲーム内CPUの対戦ロジックであり、配布除外を決定したCPU測定・ランキング機能とは別物。今回の走査結果を理由にCPU対戦ロジックまで除外対象に拡張しない。
- 167件の非テストPythonファイルについて主要なファイル操作パターンを静的確認したが、これは完全なデータフロー解析や実行時トレースではない。動的なパス生成、ライブラリ内部の書き込み、実行環境依存の分岐、未確認の非Pythonリソースを含む全永続化経路の不存在を証明するものではない。したがって監査ステータスは「主要ソースの静的走査済み／実行時・依存ライブラリ検証は未完了」とする。

## Phase 1：保存先の整理

共通のパス解決モジュールを導入し、ソース実行時は従来の `.local/`、配布版は `%LOCALAPPDATA%\\Smash\\Data\\` を基準とする。既存のファイル形式は変更せず、保存先の決定と保存処理を分離する。既存の path/root/settings_path 引数によるテスト用パス指定を維持する。

Phase 1 の対象候補は以下。

1. `mastery_store` と `mastery_backup`：DBとバックアップを同じデータ領域で管理する。
2. `replay`、`replay_storage`、`replay_exchange`、`casual_replay`：リプレイ、クリップ、交換ファイル、サムネイルの配置を一貫させる。
3. `key_config`：キー設定の保存先を配布版データ領域へ切り替える。
4. `runner.py`：各パスの組み立て・注入と、相対パスのフレーム診断CSV出力を整理する。CPU 計測・ランキング関連の保存処理は今回の配布版では対象外とする。

既存コードとの照合から、Data の配置案は 07 に記載した。特にサムネイルは現行コードで DB 親ディレクトリ配下へ保存されるため、リプレイ配下へ分離するにはパス注入の設計が必要。交換ファイルと診断ログも独立した保存先として扱う。CPU 計測・ランキングの計測データは配布版の保存対象に含めない。

開発版 `.local` から配布版への自動移行は行わない。

### Phase 1 完了条件

- ソース実行時の既定保存先が従来どおり維持される。
- 配布版の永続データが `%LOCALAPPDATA%\\Smash\\Data\\` 以下に集約され、ゲーム本体の更新・削除から分離される。
- 全保存経路の呼び出し元と保存先が対応表で追跡できる。
- path/root/settings_path を差し替える既存テストが維持される。
- パス解決の単体テスト、既存テスト、保存・再読込テストを実行する。
- Working Directory に依存する保存処理が残っていないか確認する。

## Phase 2：パッケージ化

- CPU 計測・ランキングおよびランキング用ワーカープロセスは今回の配布対象外とし、frozen 実行時のワーカー検証も行わない。
- `game_version.py` の配布版メタデータと表示値を確認する。
- リソース収集、Working Directory 非依存の読み込み、Launcher 経由と直接起動の両方を確認する。

## 追加調査：アセット所在

- `package` と `main` の recursive Git tree を確認したが、`assets/` および `theme.py` が参照する画像8点・`font.ttf` は見つからなかった。`cardmode` ブランチの recursive tree でも同様に見つからなかった。確認した tree はいずれも `truncated=false`。
- `package` の `.gitignore` に `assets/` の除外指定はなく、`.gitmodules` も存在しない。少なくとも確認したブランチの Git tree では、Git 管理・submodule としてのアセット実体は確認できない。
- `assets/` パスに対する GitHub commit history query は結果なし。ただしこれは `assets/` というパスの履歴に限るため、別パスからの移動・外部生成・ローカル未追跡ファイルの可能性を排除しない。
- よって配布アセットの入手元は引き続き未確認。ビルド工程で空の `assets/` を作るだけでは解決しないため、アセットの実体と利用許諾・生成手順を確認するまで配布パッケージの完成判定はできない。

### 依存関係・ランキング除外の追加調査と解決方針

- `pyproject.toml`、`requirements-server.txt`、`src/smash_demo.egg-info/PKG-INFO`、`requires.txt` を照合した。宣言された直接依存は `msgpack` と client extra の `pygame-ce`。現行コードでは `shared/protocol/codec.py` が `msgpack` を直接利用し、ゲーム起動時に `runner.py` が `pygame` を import する。
- `pygame-ce` の distribution 名は `pygame-ce`、import 名は `pygame`。さらに `runner.py` は `pygame._sdl2.controller` と `pygame._sdl2.video` を利用し、controller backend には fallback がある。PyInstaller の hidden import を先に推測で追加せず、固定した hook-contrib の Analysis 警告・xref と Windows 実機試験に基づき不足分だけを追加する方針とした。
- `theme.py` は画像8点と `assets/font.ttf` を参照する。画像は Working Directory 相対で読み込まれる。load_image_or_none() は画像欠落時に None を返すため、欠落が必ず起動失敗になるとは限らないが、描画品質が損なわれる可能性がある。setup_fonts() はカスタムフォント欠落時に OS フォントへ fallback する。よって画像8点は配布品質上の必須アセット、font.ttf は推奨アセットとして区別する。3ブランチの Git tree、egg-info の SOURCES.txt、pyproject の package-data 設定にも実体・収集定義は確認できず、所在・取得経路・ライセンスの確認は引き続き配布ビルドのブロッカー。音声については今回確認した参照箇所から独立した音声ファイル依存を特定できていないが、全ファイルの完全な音声利用監査を完了したという意味ではない。
- 重要な依存関係上の問題として、`menu_renderer.py` が `ui.ranking` をトップレベル import し、`ui/ranking.py` が ranking app / engine / metrics を import する。したがって現在のソース構成のまま `.spec` の excludes だけでランキング関連モジュールを除外することはできない。配布用機能構成からランキング画面の登録・UI import 経路を分離するソース変更を先行させ、その後に依存グラフから app / UI / engine / metrics / character / worker を除外する方針を `03-packaging.md` に確定した。
- `shared/simulation/cpu_ex` は通常の CPU 対戦 AI であり、CPU 計測・ランキング機能とは異なるため配布対象に残す。
- これらは調査結果を踏まえた設計上の解決方針であり、ソースコード、`pyproject.toml`、ビルド lock file、`.spec` はこの作業では変更していない。

## 未確認・検証事項

- `package` ブランチの recursive Git tree は `truncated=false` で取得でき、Python ファイルの一覧を確認した。ただし、今回の詳細な内容確認は主要な永続化モジュール、関連呼び出し元、サーバー統計モジュールに限定されている。全 Python ファイルに対する書き込み API（`open`、`Path.write_text/write_bytes`、`mkdir`、`os/shutil` のファイル操作、SQLite 接続、画像・CSV 出力等）の機械検索と、実行時トレースは未完了。したがって、未発見の書き込み処理がないとは保証できない。Phase 1 の完了前に全ソース検索結果を分類し、実機で保存先を確認する必要がある。
- 実行時 `assets/` の配置元・入手経路。`package`、`main`、`cardmode` の Git tree で参照画像8ファイルと `font.ttf` の実体が確認できず、配布物への収集可否を判断できない。Working Directory 相対参照を実行ファイル基準へ変更する設計も必要。
- Windows x64 / Python 3.11 向け lock file と PyInstaller / hook-contrib の検証済み固定バージョン。
- アセットの実体・ライセンス・CI取得方法の確定。
- 配布用機能構成からランキング画面の import / 到達経路を切り離すソース変更と、PyInstaller 依存グラフでの除外確認。
- 配布対象に含める機能の Windows 実機検証。CPU 計測・ランキングは対象外だが、通常の CPU 対戦 AI は対象。
- オンライン対戦、入力機器、オフライン起動の Windows 実機検証。
- R2 の配布対象者・アクセス制御、ビルド保持期間、ログ保存期間・ローテーション、障害時の復旧手順。
- 配布前レビューと配布開始の承認。

## 着手判定

Phase 0 の基本設計と主要な既存保存先の初期調査は完了。データ配置・保持方針は 07 に確定した。主要 Python ソースの静的走査と直接依存の初期確認も実施した。一方、アセット所在・利用許諾、ビルド依存 lock、ランキング import 経路の切り離し、実行時・依存ライブラリ検証は未完了である。Phase 1 の詳細設計を進めることは可能だが、保存経路の全件把握を Phase 1 の実装開始前提とする。これは Phase 1 の実装完了、Windows 実機検証、配布開始の承認を意味しない。


### アセット収集定義・欠落時挙動の追確認

- package、main、cardmode の再帰 Git tree を拡張子で再検索した結果、画像・フォント・音声等のバイナリアセットは各ブランチとも0件だった。
- src/smash_demo.egg-info/SOURCES.txt に assets/ 配下のファイルはなく、pyproject.toml に setuptools の package-data / data-files 設定もない。現状の Python wheel / source distribution にアセットが含まれる根拠は確認できない。
- theme.py の実装では画像ロードは load_image_or_none() を経由し、ファイル不在またはロード例外時に None を返す。フォントは font.ttf 不在時に OS フォントへ fallback する。したがって「画像がないと必ず起動不能」という以前の表現は強すぎるため修正した。画像欠落は描画品質・視認性の問題として扱い、実際の描画側が None を安全に処理できるかを Windows 実機で検証する。画像8点は配布品質上の必須アセット、カスタムフォントは推奨アセットとする。
- ここまでの調査ではアセットの所在・生成元・利用許諾を特定できていない。実ファイルを提供・特定できるまでは、推測で取得元を設定したり、仮画像で置き換えたりしない。
### ランキング除外：現行依存経路の追加確認

- client/presentation/menu_renderer.py が client/presentation/ui/ranking.py をトップレベル import し、_OVERLAY_RENDERERS['ranking'] に登録している。client/presentation/__init__.py は draw_overlay を公開し、runner がそこから利用するため、UI import は通常のクライアント起動 import 経路に入る。
- ui/ranking.py は app/ranking.py、ranking_engine.py、ranking_metrics.py を import。app/ranking.py は ranking_character.py、engine、metrics を import し、実行時には ranking_worker.py を subprocess として起動する。
- client/app/scenes/actions.py はタイトルメニュー cursor 4 で RankingSession を遅延 import して生成する。scenes/keyboard.py と scenes/controller.py は ranking state 固有の操作を持つ。runner.py は ranking マウス・ホイール入力、定期 poll、ランキング画面時の field/HUD 描画抑制、終了時 close を持つ。
- menu_renderer の import だけを外しても除外は完了しない。メニュー項目、遷移、入力、runner のライフサイクル処理を同一の配布機能構成で制御する必要がある。
- 推奨解決は、起動時に確定する開発／配布機能構成を設け、配布版 renderer からランキング UI を import せず、タイトルメニューとランキング state の入力・poll・close を無効化すること。ユーザーが設定や環境変数で配布版の除外を解除できないようにする。
- 初回分離では AppState.ranking フィールドを残してもよい。削除は互換性・テスト影響を確認した後の独立変更とし、まず配布構成で生成・import・poll・close が起きないことを保証する。
- PyInstaller excludes はソース分離後、Analysis の依存グラフと xref で到達不能を確認してから指定する。通常 CPU 対戦の shared/simulation/cpu_ai.py と shared/simulation/cpu_ex/ は保持する。
- 必須回帰範囲は、開発版ランキング全機能と、配布版の CPU 対戦・ローカル2人対戦・オンライン・チュートリアル・リプレイ・クリップ・マイページ・プロフィール保存。開発版と配布版双方のメニュー操作・focus・決定・戻るも確認する。
- 本作業は既存コードの静的調査と設計書更新のみ。ソースコード、依存関係、ビルド定義は変更していない。

### 依存関係・ビルド再現性の追確認

- `pyproject.toml` を再取得し、build-system は `setuptools>=68`、Python 要件は `>=3.11`、通常依存は `msgpack>=1.0`、client extra は `pygame-ce>=2.5` と確認した。
- `requirements-server.txt` は `msgpack>=1.0,<2.0`。`pyproject.toml` と上限指定が異なるため、直接依存の定義が一致していない。
- `requirements-dev.txt`、`requirements.txt`、`uv.lock`、`poetry.lock`、`Pipfile.lock` は package ブランチ上の指定パスで取得できなかった。少なくともこれらの一般的なファイル名による lock / dev requirements は確認できない。
- README の開発セットアップは `pip install -e ".[client]"` であり、依存バージョンの固定やハッシュ検証は行わない。現状は開発環境の再現性も限定的である。
- 依存定義の正規ソースを `pyproject.toml` とし、msgpack の範囲を `>=1.0,<2.0` に揃える方針、Windows x64 / Python 3.11 専用のハッシュ付き配布ビルド lock、pip-tools の固定、CI での `--require-hashes` インストールを `03-packaging.md` と `06-ci-cd.md` に明記した。
- ただし、この作業ではユーザーの「ここでは開発や実装を行わない」という範囲を維持し、`pyproject.toml`、`requirements-server.txt`、README、workflow、lock file は変更・生成していない。具体的なバージョンは Windows x64 runner で解決・ビルド・起動検証してから確定する。未検証のバージョン番号やハッシュは作成していない。
- workflow ファイルの存在・実行状態はこの調査では確認できていない。Actions の CI が既に lock を検査している、または配布 build が再現可能であるとは判断しない。

### PyInstaller 収集・起動リソースの追加追確認

- package ブランチの実ファイルを再取得し、client/presentation/theme.py が assets/ 相対パスで画像8点と font.ttf を参照することを確認した。画像ロード失敗時は None、カスタムフォント不在時は OS フォントへ fallback する実装である。Git tree には対象アセットの実体がないため、アセット取得元・ライセンスが未解決である点は引き続き配布ブロッカー。
- client/app/runner.py は pygame._sdl2.controller と pygame._sdl2.video.Window を関数内 import する。client/input/sdl_controller.py は Windows で pygame パッケージ配下の SDL2.dll を ctypes.CDLL でロードする fallback を持つ。PyInstaller の import 解析だけでは DLL の収集と配置が保証されないため、Analysis/xref と frozen 実行で確認する設計を 03 に追記した。
- main.py は game_logic import * と複数の互換シンボル再エクスポートを含む。配布専用 entry point を設ける案を推奨し、既存 main.py のテスト互換性を維持しながら不要な互換 API の取り込みを避ける。最終判断は Analysis/xref と frozen 実行結果に基づく。
- client/app/game_version.py は importlib.metadata.version('smash-demo') を呼び、metadata がなければ unknown を返す。03 の既存方針どおり copy_metadata('smash-demo') を .spec に設定し、frozen 実行で 0.2.0 を取得できることを受け入れ条件とする。
- theme.py の Working Directory 相対参照は配布版で解消する必要がある。source 実行と frozen 実行で基準を切り替える resource resolver を設け、frozen 時は sys._MEIPASS を基準にする設計、.spec の datas 配置先との一致、Launcher／ショートカット／別 Working Directory からの直接起動試験を 03 に明記した。
- 音声については今回の主要起動・presentation ソースでは独立ファイルのロード経路を特定できていない。音声ファイル依存が存在しないと断定せず、全ソース検索と Windows 実行時アクセス確認を残課題とする。
- これらはコードから確認した事実と設計方針の追記であり、.spec、resource resolver、entry point、assets、依存定義、workflow は変更していない。PyInstaller build・frozen 起動・SDL controller 試験は未実施。



### 配布アセットの Git tree・収集経路に関する追加監査

- `package` ブランチ HEAD `11b7e5e` の recursive Git tree を再取得した。応答は `truncated=false`、blob 276件。Pythonコード、ドキュメント、egg-info、設定ファイル以外に、画像・フォント・音声等のバイナリアセットは含まれていない。
- 同ブランチの `.gitignore` は `.local/`、Python bytecode、仮想環境のみを除外し、`assets/` は除外していない。`.gitattributes` と `.gitmodules` は tree に存在しない。このため、現行ブランチ上で LFS または submodule を通じたアセット供給が構成されている根拠も確認できない。
- `src/smash_demo.egg-info/SOURCES.txt` にアセットの列挙はなく、`pyproject.toml` に setuptools の `package-data` / `data-files` 設定もない。現状の Python package 定義からアセットが wheel / sdist に収録されるとは判断できない。
- `theme.py` の画像8点と `font.ttf` はコード上の参照が存在する一方、Git tree に実体がない。アセットの外部保管、ローカル未追跡ファイル、生成処理の有無は GitHub 上の調査だけでは判定できず、入手元・権利者・再配布許諾は依然未確認。
- 解決方針として、03 にアセット manifest、SHA-256 検証、必須画像8点のビルド時 fail-fast、フォントのライセンス確認、オフライン配布 ZIP への同梱、Working Directory 非依存の受け入れ試験を追加した。アセット実体と権利情報の確認までは配布完成判定を保留する。
- この追加監査は Git tree・設定・package metadata の確認であり、ユーザーのローカル作業ディレクトリや未追跡ファイルを検査したものではない。全 Python ファイルの実行時リソースアクセスを網羅した証明でもない。


### 起動時アセット読み込み失敗の原因確認と対応方針

- `src/smash_demo/client/app/runner.py` の初期化処理で `load_assets(pygame_mod, PLAYER_CORE_RADIUS, BALL_RADIUS)` が呼ばれていることを確認した。したがって、アセット読み込み関数が起動時に呼ばれていないという仮説は、現行コードとは一致しない。
- 実際の問題は `src/smash_demo/client/presentation/theme.py` の探索・失敗処理にある。`load_image_or_none()` は Working Directory 相対の `assets/<filename>` を探索し、ファイルが存在しない場合はログを出さず `None` を返す。ファイルが存在して decode に失敗した場合だけ `print()` する。このため、Working Directory が想定と異なる、または assets が存在しない場合でも起動が継続し、画像欠落が見えにくい。
- `setup_fonts()` も Working Directory 相対であり、font.ttf 不在時は OS フォントへ fallback する。ファイルが存在するが壊れている場合の fallback は実装されていない。
- 画像8点の実体は package ブランチの Git tree で未確認。ゲーム画面での実際の表示状態や描画側の `None` 処理は Windows 実機で未検証であり、現時点では画像が実際に失敗していると断定はしない。ただし、無言の欠落を許容する現行実装であることは確認済み。
- 解決として 03 に、Working Directory 非依存 resolver、必須画像8点の起動前 decode 検証、配布版 fail-fast、開発版 logger 記録、font.ttf の安全な OS fallback、欠落・破損・別 Working Directory のテスト条件を追加した。
- この対応は設計文書の更新であり、ユーザーが指定した「ここでは開発や実装を行わない」範囲を維持してソースコード・テスト・PyInstaller 設定は変更していない。実装・Windows 実機試験は未実施。アセット実体と利用許諾も未解決のため配布ブロッカーは継続する。
