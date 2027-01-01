# 03 パッケージ化

## 方針

Python / pygame-ce を PyInstaller `onedir` で構成し、Windows x64 向け ZIP として配布する。実行ファイル名は `Smash.exe`。配布用 `.spec` を新規作成し、ビルド設定をコードレビュー可能な形で管理する。

現行の開発起動口はリポジトリ直下の `main.py`。ただし、このファイルはテスト互換の再エクスポートと `game_logic import *` を含むため、配布用エントリーポイントとして最適かは未確定。PyInstaller の依存グラフを確認し、不要な互換モジュールを取り込む場合は、ゲーム起動だけを担当する最小エントリーポイントを別途設ける。

```text
Smash-windows-x64.zip
  Smash.exe
  _internal/ ...
  assets/ ...
```

実際の配置と収集対象はビルド解析結果および実機テストで確定する。仮想環境、テスト、Git 管理情報、開発者の保存データは含めない。

## 依存関係とビルド環境

### 確認済みの直接依存

| 用途 | Distribution名 | Python import名 | 現在の定義 | 方針 |
|---|---|---|---|---|
| 通信シリアライズ | `msgpack` | `msgpack` | `pyproject.toml` は `>=1.0`、`requirements-server.txt` は `>=1.0,<2.0` | 依存範囲を `>=1.0,<2.0` に統一する |
| ゲームクライアント | `pygame-ce` | `pygame` | client extra の `>=2.5` | 配布ビルドでは `.[client]` を必須とする。PyPI の別パッケージ `pygame` と混同しない |

`pygame-ce` は distribution 名と import 名が異なる。コードは `import pygame` を使用するが、インストール対象は `pygame-ce` とする。サーバー用の `requirements-server.txt` はクライアント配布環境の依存定義として使用しない。

### バージョン固定と再現可能なビルド

現行の `pyproject.toml` は下限指定のみであり、依存バージョンの再現性を保証しない。さらに `msgpack` は `pyproject.toml` が `>=1.0`、`requirements-server.txt` が `>=1.0,<2.0` で不一致である。lock file、pip-tools の固定定義、配布用ビルド依存の固定定義はいずれも確認できていない。

以下を設計上の解決方針として確定する（この調査ではソース・依存定義ファイルは変更しない）。

1. **直接依存の正規定義は `pyproject.toml` とする。** `msgpack` の互換範囲は `>=1.0,<2.0` に統一する。サーバー用 requirements は同じ制約を維持し、将来の変更時に両者の差分を CI で検出する。実際の定義変更は依存関係変更として別途レビューする。
2. 配布ビルド用入力ファイル `requirements-build.in` を追加し、プロジェクトの client extra（`.[client]`）、PyInstaller、`pyinstaller-hooks-contrib` を明示する。PyInstaller は配布ビルド専用依存とし、ゲームの通常実行依存へ混在させない。
3. Windows x64 / Python 3.11 の Windows runner 上で pip-tools を実行し、`requirements-build-win-x64-py311.lock` を生成する。lock には全推移依存とハッシュを含める。Linux 等で生成した lock を Windows ビルドに流用しない。
4. lock 生成ツールの pip-tools とその実行環境も別の固定ファイルで管理し、バージョン更新はレビュー対象とする。Python の正確なパッチ版、pip、pip-tools、PyInstaller、hook-contrib、pygame-ce、msgpack の採用版は Windows 上のビルド・起動検証を通して決める。未検証の値を推測で記載しない。
5. CI は lock file から `pip install --require-hashes -r requirements-build-win-x64-py311.lock` でインストールし、別途 `pip install -e .[client]` を実行しない（lock 外の再解決を防ぐ）。lock の再生成・更新は通常の配布ビルドから分離する。
6. CI では lock file の整合性検査と、lock に記載された依存のみでの PyInstaller build・起動スモークテストを行う。Python minor version または対象 OS / architecture を変える場合は対応する lock を別途用意する。

**未完了事項：** lock file の生成・コミット、pip-tools の固定、依存範囲の実ファイル修正、Windows runner でのビルド・起動検証。これらは現状の調査だけでは完了扱いにしない。

## PyInstaller の収集方針

- `game_version.py` は `importlib.metadata.version("smash-demo")` を呼び出す。PyInstaller は distribution metadata を通常自動収集しないため、`.spec` で `copy_metadata("smash-demo")` を使用し、frozen 実行時も `0.2.0` を取得できることを受け入れ条件とする。
- `pygame` は通常の import に加えて `pygame._sdl2.controller` と `pygame._sdl2.video` を利用する。まず固定した PyInstaller / hook-contrib の標準 hook と Analysis 結果を利用し、警告・実機で不足が確認されたモジュールだけを hidden import として追加する。
- 根拠のない `collect_all("pygame")` やワイルドカード hidden imports は初期設定に入れない。不要なデータやバイナリの過剰収集を避け、Analysis 警告と実機テストから必要性を判断する。
- `msgpack` は通常 import されるため、標準の依存解析で収集されることを確認する。
- `datas`、`binaries`、`hiddenimports` はビルド警告・xref 依存グラフ・実行試験を根拠に管理する。

### 追加確認：起動口とネイティブ DLL

- 現行 main.py は game_logic import * と複数の互換シンボル再エクスポートを含む。配布版の起動口として流用すると互換 API まで依存解析対象になる可能性があるため、smash_demo.client.app.main を呼ぶだけの専用 entry point を設ける案を推奨する。既存 main.py とテスト互換 API は維持する。
- client/app/runner.py は関数内で pygame._sdl2.controller と pygame._sdl2.video.Window を import する。import 文として静的に存在するため、まず Analysis と xref で収集を確認し、不足が実証された場合だけ hidden import を追加する。
- client/input/sdl_controller.py は Windows で Path(pygame_module.__file__).parent / SDL2.dll を ctypes.CDLL に渡す。これは Python import graph だけでは収集・配置を保証できないため、frozen 成果物に SDL2.dll が存在し、実行時に同じパスからロードできることを確認する。
- コントローラー検証では pygame._sdl2.controller が利用できる経路と、例外時に SDL2.dll を直接ロードする fallback の両方を確認する。DLL 欠落・ロード失敗時に既存コードが警告を出してキーボード等で継続できることも確認する。
- main.py を配布用 entry point に使うか、専用 entry point に切り替えるかは PyInstaller Analysis の xref と frozen 実行で最終判断する。現時点で .spec は存在せず、どちらの構成も実ビルド検証済みではない。

### 追加確認：リソース解決

- theme.py は assets/ を Working Directory 相対で参照する。配布版では起動時の os.chdir() に依存させず、専用 resource resolver でソース実行時のプロジェクト assets/ と frozen 実行時の PyInstaller バンドル領域を切り替える。frozen 側は sys._MEIPASS を基準にし、.spec の datas の配置先と resolver の相対パスを一致させる。
- Launcher 経由、ショートカット、別ディレクトリを Working Directory とした Smash.exe 直接起動の3条件で、画像・フォントの読み込みと起動を確認する。
- 画像8点は配布品質上の必須アセット、font.ttf は日本語表示品質のための推奨アセットとする。load_image_or_none() は None を返すため、欠落時に描画処理が安全であるかは実機確認する。

### distribution metadata の受け入れ

- client/app/game_version.py は importlib.metadata.version('smash-demo') を呼び、metadata が見つからない場合は unknown を返す。既存方針どおり .spec で copy_metadata('smash-demo') を収録し、frozen 実行でも対象コミットの project version（現時点では 0.2.0）を返すことを確認する。
- metadata の収録確認はファイルの存在だけでなく、frozen 実行内で game_version() を呼び出した結果で判定する。
## リソース・アセット

`theme.py` は次の画像とカスタムフォントを参照する。

- `p1.png`
- `p2.png`
- `ball.png`
- `smash.png`
- `card_heal.png`
- `card_power.png`
- `card_speed.png`
- `card_smash.png`
- `font.ttf`

現時点で package、main、cardmode の各ブランチの再帰 Git tree に画像・フォント・音声等のバイナリアセットは1件も確認できず、src/smash_demo.egg-info/SOURCES.txt にもアセットは列挙されていない。また pyproject.toml に package-data / data-files の設定はない。したがって、PyInstaller の設定だけでは解決できない。配布ビルドを有効にする前に、実ファイルの保管場所、取得方法、生成手順、ライセンス・利用許諾を確定し、CI が再現可能に取得できるようにする。所在が確認できないファイルを空ファイルや仮画像で代替して完成扱いにしない。

`theme.py` の現行参照は `assets/` の Working Directory 相対である。配布版では実行ファイルの配置に依存しないリソース解決へ変更し、`.spec` の `datas` と参照先を一致させる。setup_fonts() は font.ttf がない場合に OS フォントへ fallback し、load_image_or_none() は画像がない／読み込みに失敗した場合に None を返す。このため、画像8点の欠落が必ず起動失敗になるとは限らないが、プレイヤー・ボール・カード画像が表示されない、または代替描画になる可能性がある。したがって画像8点は配布品質上の必須アセット、font.ttf は日本語表示品質を左右する推奨アセットとして区別する。画像 None 時の各描画側の fallback が適切かは実機確認し、欠落時の挙動を受け入れ条件に含める。

## CPU 計測・ランキングの除外

配布版では CPU 計測・ランキング機能を提供しない。ただし、現行ソースは単純な PyInstaller `excludes` だけでは安全に除外できない。

確認済みの依存経路：

- `client/presentation/menu_renderer.py` が `client/presentation/ui/ranking.py` の `draw_ranking` をトップレベルで import する。
- `ui/ranking.py` は `client/app/ranking.py`、`ranking_engine.py`、`ranking_metrics.py` を import する。
- `menu_renderer.py` は画面名 `ranking` と描画関数の対応を持つ。
- `runner.py` はランキング画面のマウス・ホイール操作を処理する。
- `ranking.py` は worker を `python -m smash_demo.client.app.ranking_worker` として別プロセス起動する。

このため、現在の依存関係のまま ranking モジュールだけを `.spec` で除外すると、起動時の import error または画面描画時の不整合を起こす。**除外を成立させるには、パッケージ用の機能構成からランキング画面の登録・到達経路・UI import を切り離すソース変更が先に必要**。その後にランキングの app / UI / engine / metrics / character / worker モジュールを依存グラフから除外する。

実装時の完了条件：

1. 配布用の画面構成にランキング項目・ランキング画面が存在しない。
2. 配布用エントリーポイントから `ui.ranking` とランキング関連モジュールへの import 経路がない。
3. PyInstaller の xref / Analysis 結果にランキング関連モジュールと worker が含まれない。
4. CPU 対戦 AI（`shared/simulation/cpu_ai.py` および `shared/simulation/cpu_ex/`）は通常ゲーム機能なので除外しない。
5. 配布版でタイトル画面、ローカル対戦、オンライン対戦、リプレイ、プロフィール等の対象機能が正常に動作する。

既存ソース実行環境のランキング機能を削除・変更する要件ではない。開発版と配布版で機能差を持たせる境界を設計し、通常開発環境の機能を維持する。

## パッケージ対象外

今回のパッケージには CPU 計測・ランキング機能を含めない。上記の import 経路切り離しが完了するまでは、ランキング除外を達成したビルドを作成できない。ランキング専用依存が他の機能に必要ないかも依存グラフで確認する。

## 互換性確認

- Python 未導入の Windows 10/11 x64 環境で起動する。
- 管理者権限なしで動作する。
- Launcher 経由と `Smash.exe` 直接起動の双方で、Working Directory に依存しない。
- SDL2 controller / video の初期化と、コントローラー未接続時の fallback が動作する。
- `game_version()` が `unknown` ではなく manifest の版と整合する値を返す。
- 画像・フォントが収集され、アセット欠落による描画劣化がない。
- CPU 計測・ランキングは配布物に含まれず、通常 CPU 対戦は動作する。

## 受け入れ

Python 未導入環境での起動、管理者権限なしの動作、主要ゲーム機能、設定・進行・リプレイの保存と再起動を確認する。CPU 計測・ランキングは配布対象外とし、CPU 対戦は受け入れ対象に含める。Windows 実機試験は未実施。

## 配布版からのランキング機能除外：実装境界の確定

### 現行コードで確認した依存経路

ランキングは画面描画・入力・状態・ライフサイクルに分散している。

| 起点 | 現行の依存・処理 | 配布版での扱い |
|---|---|---|
| client/presentation/__init__.py | menu_renderer.draw_overlay を公開 | 公開 API を維持し、配布用 renderer を選択可能にする |
| client/presentation/menu_renderer.py | ui.ranking.draw_ranking をトップレベル import、_OVERLAY_RENDERERS に ranking を登録 | 配布版 renderer では ranking import と登録を行わない |
| client/presentation/ui/ranking.py | ranking app / engine / metrics を import | 配布版 Analysis から到達不能にする |
| client/app/scenes/actions.py | タイトルメニュー cursor 4 で RankingSession を遅延 import・生成 | 配布版メニューから項目を外し、当該 import・遷移を実行しない |
| client/app/scenes/keyboard.py | ranking state のキー入力処理 | 配布版では ranking state に入れない |
| client/app/scenes/controller.py | ranking state のコントローラー処理 | 配布版ではランキング固有操作を含めない |
| client/app/runner.py | ranking マウス・ホイール入力、poll、描画抑制、終了時 close | 配布版からランキング固有処理を除去し、通常描画・終了処理を維持 |
| client/app/state.py | ranking: Any = None | 初回分離では残してもよい。削除は互換性確認後の独立変更 |

### 推奨する最小変更設計

1. 起動時に開発実行／配布実行の機能構成を一度だけ確定する。配布版の除外をユーザー設定や環境変数で解除できる設計にはしない。
2. 描画依存を分離する。配布版の draw_overlay が ui.ranking を import しない構成にする。通常のタイトル、対戦、チュートリアル、マイページ、リプレイの描画 API は維持する。
3. メニューと入力を同じ機能構成で制御する。配布版タイトルメニューからランキング項目を除き、RankingSession の import・生成を実行不能にする。keyboard / controller / runner のランキング固有分岐も無効化する。
4. 初回分離では AppState.ranking を残してもよい。ただし配布版で生成・poll・close されないことをテストする。状態フィールドの削除は別変更とする。
5. PyInstaller excludes はソース分離後にのみ指定する。依存グラフと xref / Analysis warning で到達不能を確認したうえで除外する。excludes を先行指定しない。

### 除外候補と保持対象

除外候補は client/presentation/ui/ranking.py、client/app/ranking.py、ranking_engine.py、ranking_metrics.py、ranking_character.py、ranking_worker.py。実際のファイル名と import graph をビルド Analysis で照合し、到達不能なものだけを除外する。

shared/simulation/cpu_ex/ および通常 CPU 対戦で使う shared/simulation/cpu_ai.py はランキング計測とは別機能であり、必ず保持する。通常の対戦シミュレーション、チュートリアル、リプレイ、プロフィール、マイページ、オンライン対戦も保持対象とする。

### 必須テスト・受け入れ条件

- 開発実行では従来どおりランキング画面へ遷移し、計測・中断・再開・履歴閲覧・終了処理が動作する。
- 配布構成ではタイトルメニューにランキング項目が存在せず、ランキング用モジュールが import されない。
- 配布構成で CPU 対戦、ローカル2人対戦、オンライン、チュートリアル、リプレイ再生・クリップ、マイページ、プロフィール保存が動作する。
- frozen 実行で ModuleNotFoundError がなく、PyInstaller Analysis にランキング用 UI / engine / worker が含まれない。
- 配布構成の機能フラグをユーザー側から変更してランキングを再有効化できない。
- 開発用と配布用の両方でタイトルメニューの cursor / focus / 決定・戻る操作が破綻しない。

この分離はソース変更が必要なため、本作業では未実施。実装は別作業として扱う。

## アセットの管理・ビルド検証方針

### 現状の確認結果

- `package` ブランチの HEAD（`11b7e5e`）から取得した recursive Git tree は `truncated=false`、blob は276件。Pythonコード・Markdown・egg-info・設定ファイル以外の画像、フォント、音声等のアセットファイルは確認できなかった。
- `.gitignore` の内容は `.local/`、Python bytecode、仮想環境のみで、`assets/` を除外していない。`.gitattributes` と `.gitmodules` は Git tree 上に存在しない。したがって、確認したブランチの Git tree では Git LFS 設定や submodule によるアセット供給も確認できない。
- `src/smash_demo.egg-info/SOURCES.txt` にアセットファイルは列挙されず、`pyproject.toml` に `package-data` / `data-files` の設定もない。現状の package metadata から wheel / sdist にアセットが収録される根拠はない。
- `theme.py` が参照する画像8点（`p1.png`、`p2.png`、`ball.png`、`smash.png`、`card_heal.png`、`card_power.png`、`card_speed.png`、`card_smash.png`）と `font.ttf` の所在・取得元・利用許諾は未確認。リポジトリ外の開発者PCにのみ存在する可能性は、GitHub上の調査では判定できない。

### 確定する配布要件

1. 配布ビルドに必要なアセットは、原則として Git 管理下の明示されたディレクトリに置く。外部保管が必要な場合は、バージョン固定された取得元、認証方法、取得手順、期待する SHA-256、ライセンス情報をビルド入力として文書化する。開発者PCの暗黙のローカルファイルをビルド入力にしない。
2. 画像8点は必須アセットとし、1点でも欠落・破損・形式不一致ならビルドを失敗させる。実行時の `load_image_or_none()` が `None` を返すことを、配布ビルドで欠落を許容する理由にしない。
3. `font.ttf` は現状の実装では OS フォント fallback があるため推奨アセットとする。ただし、同梱する場合は再配布可能なライセンスを確認し、対象 Windows 環境で日本語グリフの表示を検証する。非同梱の場合も、日本語表示の fallback 品質を Windows 実機で確認する。
4. アセット一覧を manifest 化し、少なくとも相対パス、必須／任意、用途、サイズ、SHA-256、取得元、ライセンス／権利者を記録する。ビルド時に manifest と実ファイルを照合し、欠落・予期しない差し替え・ハッシュ不一致を検出する。
5. 実行時にインターネットからアセットを暗黙に取得しない。オフライン起動要件と整合させ、全アセットを配布 ZIP 内に収録する。
6. アセットの実体と権利情報が確定するまでは、仮画像・仮フォントで置き換えず、配布ビルド完成と判定しない。

### 受け入れ試験への追加

- manifest に記載された全必須アセットが成果物内に存在し、SHA-256 が一致する。
- Working Directory をゲームフォルダ以外にして起動しても、画像・フォントを正しいリソース基準から読み込める。
- Launcher 経由、ショートカット、別 Working Directory からの直接起動で表示結果が一致する。
- 画像読み込み失敗時の `None` が全描画経路で安全に処理されることを確認する。ただし、必須アセットの欠落を正常な受け入れ状態とはしない。


## 起動時アセット読み込みの診断・失敗処理

### 現行実装の確認結果

- `client/presentation/theme.py` の `load_assets()` はゲーム初期化時に呼ばれ、プレイヤー画像2点、ボール画像2点、カード画像4点を読み込む。したがって、アセット読み込み処理自体が起動時に呼ばれていないわけではない。
- `load_image_or_none()` は `os.path.join("assets", filename)` を使うため、探索先はプロセスの Working Directory に依存する。ファイルが存在しない場合はログを出さず `None` を返す。ファイルが存在していて読み込みに失敗した場合だけ標準出力へメッセージを出す。
- `setup_fonts()` も Working Directory 相対の `assets/font.ttf` を参照する。ファイルがない場合は OS フォントへ fallback するが、ファイルが存在していて Font の生成に失敗した場合の例外処理はない。
- 画像ロードの `None` が描画側でどう扱われるかは、すべての描画経路について未検証。画像欠落が起動失敗にならず、描画の欠落として現れる可能性がある。
- package ブランチの Git tree には参照対象の画像・フォント実体がなく、アセットの供給元も未特定。よって、現時点で「ゲーム開始時にアセットが正常に読み込まれている」とは判断できない。

### 解決設計

1. **リソースパスを一元解決する。** `theme.py` 内で直接 Working Directory 相対パスを組み立てない。source 実行時はプロジェクトルート基準の `assets/`、PyInstaller frozen 実行時は `sys._MEIPASS/assets/` を返す専用 resolver を用意する。PyInstaller `datas` の配置先も `assets/` に統一する。ゲーム起動時の `os.chdir()` による回避は採用しない。
2. **画像8点を必須アセットとして扱う。** `p1.png`、`p2.png`、`ball.png`、`smash.png`、`card_heal.png`、`card_power.png`、`card_speed.png`、`card_smash.png` の各ファイルについて、存在確認だけでなく pygame による decode と期待サイズへの変換まで検証する。欠落・破損・読み込み例外はファイル名と絶対探索パスを含む診断情報にする。
3. **起動前に必須アセットを検証する。** 配布版はゲーム画面を表示する前に全必須画像を検証し、1点でも不正なら初期化を中断する。ユーザーには不足ファイル名を含む、復旧可能なエラーメッセージを表示する。半端な `ClientAssets` を生成してゲームループへ進めない。
4. **開発版では原因を隠さない。** 開発実行でも欠落・破損を警告ログへ記録し、ファイル名・探索パス・例外を確認できるようにする。開発中の作業継続のため fallback 描画を残す場合でも、警告なしに `None` を返す挙動は廃止する。標準出力だけに依存せず、既存 logger を利用する。
5. **フォントは任意アセットとして扱う。** `font.ttf` がない場合は OS フォント fallback を継続する。存在するが破損・読み込み不能の場合も例外で起動全体を落とさず、警告を記録して OS フォントへ fallback する。日本語グリフの表示品質は Windows 実機で検証する。
6. **アセット定義を manifest と照合する。** ビルド時に必須画像8点の存在・形式・SHA-256 を検証し、manifest と成果物の不一致を fail-fast とする。実体・取得元・利用許諾が確定するまでは manifest のハッシュや権利情報を推測で埋めない。
7. **失敗をテスト可能にする。** resolver、欠落、破損、権限エラー、Working Directory 変更、frozen 配置を個別にテストする。pygame 初期化後の画像 decode を含むため、単純なファイル存在テストだけで完了扱いにしない。

### 受け入れ条件

- 起動時に必須画像8点すべてが検証され、成功時は各画像が非 `None` の状態で `ClientAssets` に格納される。
- 必須画像が1点でも欠落・破損していれば、配布版はゲームループ開始前に明示的なエラーで停止する。
- 開発版では欠落・破損時に logger へファイル名・絶対パス・原因が記録され、無言で欠落を許容しない。
- `font.ttf` の欠落・破損では OS フォントへ fallback し、診断ログを残す。
- リポジトリルート以外を Working Directory にした source 実行、およびゲームフォルダ以外を Working Directory にした frozen 実行で同じアセットが解決される。
- Launcher 経由、ショートカット、直接起動の各経路でリソース解決結果が一致する。
- アセット実体・ライセンス・再現可能な取得元が確定するまで、配布ビルドの完成判定を行わない。

本項はコード確認に基づく設計の確定であり、現時点では `theme.py` や runner、描画側、テスト、PyInstaller 設定を変更していない。