# 開発版パッケージ配布設計

## 1. 目的

本書は、Smash の開発版を開発者・テスターが利用できる形でパッケージ化し、継続的に配布・更新するための概要設計を定義する。

本配布環境は開発・検証用途であり、一般ユーザー向けの正式リリース環境ではない。一般公開を目的とした配布サイトや公開ページは構築しない。

## 2. 基本方針

- 配布対象は Windows 10 / 11、x64 とする。
- 対象ゲームは既存の Python / pygame-ce 実装とする。
- PyInstaller の `onedir` 形式でパッケージ化し、ZIP で配布する。
- ゲームのエントリーポイントは `main.py`、生成する実行ファイル名は `Smash.exe` とする。
- パッケージ設定は `.spec` ファイルで管理する方針とする。
- Launcher は C# / WPF / .NET 10 LTS、Windows x64 を対象とする。
- 配布チャネルは当面 `dev` のみとする。
- 配布先ストレージは Cloudflare R2、CI/CD は GitHub Actions とする。
- 配布は GitHub Actions から手動で開始し、対象コミットを指定する。対象ブランチは `package` を基本とする。
- GitHub Pages、Cloudflare Pages、Workers、D1 は初期構成では使用しない。
- Unity / C# への移行は将来の選択肢とし、現段階で不要な抽象化や移行用構造を導入しない。

## 3. 全体構成

```text
開発者
  |
  | GitHub Actions を手動実行（対象コミットを指定）
  v
GitHub Actions
  |  Test -> Build -> Package -> Publish
  v
Windows x64 ZIP package
  |
  | upload
  v
Cloudflare R2
  |  latest.json / build package
  v
Smash Launcher
  |  manifest 取得・download・展開・起動
  v
Smash Game
```

通常のコミット・Pull Request ではテストを実行し、配布工程は手動実行とする。GitHub Actions が指定コミットからゲームをビルドし、生成物を R2 に配置する。Launcher は R2 上のマニフェストを参照して、利用可能なビルドの確認、ダウンロード、インストール、起動を行う。

## 4. ゲームパッケージ

| 項目 | 方針 |
|---|---|
| OS | Windows 10 / 11 |
| Architecture | x64 |
| Language / Runtime | Python 3.11 以上（依存バージョンは別途固定） |
| Framework | pygame-ce |
| Packaging | PyInstaller `onedir` |
| Archive | ZIP |
| Entry point | `main.py` |
| Executable | `Smash.exe` |

パッケージには実行に必要な依存ファイルとリソースを含める。仮想環境、テスト、Git 管理情報、開発者の保存データは含めない。Python がインストールされていない Windows 環境でも起動できることを受け入れ条件とする。

今回のパッケージには CPU 計測・ランキング機能を含めない。ランキング画面、計測処理、ワーカープロセス、計測データは配布対象外とし、受け入れ試験にも含めない。これは既存ソースコードから機能を削除する方針ではなく、今回の配布版で利用可能にしないという範囲指定である。パッケージ化にあたっては、画像・音声・フォント等のリソースがカレントディレクトリに依存せず読み込めること、Launcher 経由と直接起動の双方で動作することを確認する。

## 5. 配布ストレージ

Cloudflare R2 上の基本構成は次のとおりとする。

```text
distribution/
└── dev/
    ├── latest.json
    └── builds/
        └── <buildId>/
            └── Smash-windows-x64.zip
```

- `latest.json` は `dev` チャネルで現在配布するビルドを示す。
- ZIP は `buildId` ごとの固定パスに配置する。
- 既存ビルドの ZIP は上書きしない。
- ZIP のアップロードが完了した後、最後に `latest.json` を更新する。
- 配布工程が途中で失敗した場合、`latest.json` は更新しない。
- ローカルには現行ビルドと直前ビルドの最大 2 世代を保持する。R2 上の古いビルドの保持・削除方針は運用開始前に別途確定する。

## 6. マニフェスト

`distribution/dev/latest.json` を最新ビルド情報とする。スキーマは `schemaVersion: 1` とし、全フィールドを必須とする。

```json
{
  "schemaVersion": 1,
  "channel": "dev",
  "version": "0.2.0",
  "buildId": "20261225-001",
  "commit": "<git-commit-sha>",
  "platform": "windows",
  "architecture": "x64",
  "publishedAt": "2026-12-25T00:00:00Z",
  "package": {
    "path": "builds/20261225-001/Smash-windows-x64.zip",
    "sha256": "<64-character-lowercase-hex>",
    "sizeBytes": 123456789
  },
  "entryPoint": "Smash.exe",
  "minimumLauncherVersion": "0.1.0"
}
```

上記は形式例であり、実際の配布ビルドを示すものではない。

- `schemaVersion` は整数、その他の値は文字列とする。`package` はオブジェクトとする。
- `channel` は初期段階では `dev`、`platform` は `windows`、`architecture` は `x64` とする。
- `version` は表示用、`commit` はビルド元の追跡用とする。
- 更新要否は `version` ではなく、一意な `buildId` の一致で判定する。
- `package.path` は `distribution/dev/` からの相対パスとする。
- `package.sha256` と `package.sizeBytes` を必須とし、Launcher はダウンロード後にハッシュとサイズを検証してから展開する。
- パス traversal を防ぐため、`package.path` と ZIP 内の各エントリの展開先を検証する。
- `publishedAt` は UTC の ISO 8601 形式とする。
- `minimumLauncherVersion` は major.minor.patch 形式とし、Launcher が対応バージョンを満たさない場合は更新を開始しない。
- 未対応の `schemaVersion` を受け取った場合は、推測で処理せず更新を中断して案内する。

## 7. Launcher

Launcher は C# / WPF / .NET 10 LTS で実装する。初期版の主な責務は以下とする。

1. `dev` チャネルのマニフェスト取得と内容確認
2. インストール済みビルドとの比較
3. ZIP のダウンロード
4. `staging/` への展開
5. 展開内容とエントリーポイントの確認
6. 新ビルドの配置とインストール状態の更新
7. ゲームの起動・終了状態の管理
8. Launcher / Game のログ保存

初期版では差分更新、複数チャネル切り替え UI、Launcher 自身の自動更新は実装しない。Launcher 自体の更新は手動で行う。

### 状態と操作

| 状態 | 主な表示・操作 |
|---|---|
| Checking | 確認中、操作不可 |
| NotInstalled | Install |
| Ready | Play |
| UpdateAvailable | Update |
| Downloading / Installing | 操作不可、進捗表示 |
| Launching / Running | 重複起動・更新不可 |
| Offline | 有効なローカル版があれば Play |
| Error | エラー表示、可能な場合 Retry |

更新完了後にゲームを自動起動しない。ユーザーが Play を選択して起動する。Launcher を終了しても、起動済みゲームを強制終了しない。

## 8. ローカル保存先とデータ管理

配布版の基準保存先は `%LOCALAPPDATA%\\Smash\\` とする。

```text
%LOCALAPPDATA%/
└── Smash/
    ├── Launcher/
    ├── Game/
    │   ├── builds/
    │   │   ├── <currentBuildId>/
    │   │   └── <previousBuildId>/
    │   ├── staging/
    │   └── install-state.json
    ├── Data/
    │   ├── settings/
    │   ├── progress/
    │   ├── replays/
    │   └── backups/
    └── Logs/
```

| パス | 用途 |
|---|---|
| `Launcher/` | Launcher 関連ファイル |
| `Game/builds/` | ビルドごとのゲーム本体。現行と直前の最大 2 世代を保持 |
| `Game/staging/` | ダウンロード・展開中の一時データ |
| `Game/install-state.json` | Launcher が管理するインストール状態 |
| `Data/settings/` | キー設定等 |
| `Data/progress/` | 進行状況・プロフィール等 |
| `Data/replays/` | リプレイ等 |
| `Data/backups/` | バックアップ |
| `Logs/` | Launcher / Game のログ |

`Data/` 以下の分類は暫定であり、既存コードの全保存処理・呼び出し元を照合してファイル名と形式を確定する。Launcher はユーザーデータの内部形式を直接編集しない。

開発中に使用している `.local/` は従来どおり維持し、配布版への自動移行は行わない。標準アンインストールではゲーム本体と Launcher を削除し、`Data/` は保持する。完全削除は標準アンインストールとは分けた明示操作とする。

旧ビルドへの切り戻しは実行ファイルの世代を戻すものであり、ゲームデータの形式や内容の巻き戻しは保証しない。

## 9. インストール・更新フロー

1. Launcher が `latest.json` を取得する。通信できない場合、インストール済みで有効なビルドがあればオフライン起動を可能にする。
2. マニフェストのスキーマ、必須項目、Launcher の最低対応バージョンを確認する。
3. `buildId` をインストール済み状態と比較する。
4. 初回インストールまたは更新が必要な場合、ZIP を `staging/` にダウンロードする。
5. 一時ディレクトリに展開し、必要な構成と `Smash.exe` の存在を確認する。
6. 新ビルドを `Game/builds/<buildId>/` に配置する。
7. `install-state.json` を更新して使用ビルドを切り替える。
8. Ready 状態に戻し、ユーザー操作による起動を待つ。

ダウンロード・展開・配置に失敗した場合は現行ビルドを維持し、不完全なビルドを使用中として扱わない。中断後に残った `staging/` は次回起動時に整理する。ゲーム実行中は重複起動、更新、ビルド切り替え、ビルド削除を行わない。

## 10. インストール状態

`Game/install-state.json` は次の形式を基本とする。

```json
{
  "schemaVersion": 1,
  "currentBuildId": "20261225-001",
  "previousBuildId": null,
  "installedAt": "2026-12-25T00:00:00Z"
}
```

- `schemaVersion` は整数 `1`。
- `currentBuildId` は現在利用するビルド ID。
- `previousBuildId` は直前のビルド ID。初回インストール時は `null`。
- `installedAt` は UTC の ISO 8601 形式。

## 11. CI/CD

GitHub Actions の実行方針は以下とする。

- 通常のコミット・Pull Request: テストを実行する。
- 配布: GitHub Actions から手動で開始し、`package` ブランチを基本に対象コミットを指定する。
- 配布工程: 対象コミット取得、Windows ビルド環境準備、依存関係セットアップ、テスト、PyInstaller ビルド、配布物検証、ZIP 作成、R2 への配置、`latest.json` 更新。

ビルドと検証に成功した後に ZIP をビルド固有パスへアップロードし、最後に `latest.json` を更新する。途中で失敗した場合は最新ビルド情報を更新しない。Python / 依存バージョン、Actions の具体的な設定、R2 の実環境設定は実装着手時に確定する。

## 12. 開発・運用上の前提と未確定事項

- 本環境は開発・検証用であり、本番環境ではない。一般ユーザー向けの公開は行わない。
- 配布対象者と R2 オブジェクトのアクセス範囲は、配布開始前に別途確定する。
- R2 上のビルド保持期間・削除方針、ログの保存期間・ローテーション、障害時の再公開手順は未確定。
- 主要な保存先と呼び出し経路は調査済み。全書き込み処理の最終検索、リソース収集対象、PyInstaller 上の子プロセス動作は未検証。
- Windows 実機でのオンライン対戦、入力機器、オフライン起動等の検証は未実施。CPU 計測・ランキングおよびそのワーカーは今回の配布対象外。
- 配布物の実装・実機検証・配布は未実施。

## 13. 実装フェーズ

| Phase | 内容 | 主な完了条件 |
|---|---|---|
| Phase 0 | 要件・設計・既存コード初期調査 | 概要設計と詳細設計の整合、主要保存先・呼び出し経路・子プロセスの初期調査結果を記録 |
| Phase 1 | ローカルデータ保存先の整理 | ソース実行時は従来の `.local/`、配布版は `%LOCALAPPDATA%\\Smash\\Data\\` を使用。既存形式を維持 |
| Phase 2 | ゲームのパッケージ化 | Windows x64 ZIP を再現可能に生成し、配布対象の主要機能を検証 |
| Phase 3 | Launcher 実装 | 初回導入、更新、起動、オフライン起動、失敗時の現行ビルド維持が動作 |
| Phase 4 | CI/CD・R2 連携 | 指定コミットからビルドし、ZIP 配置後にマニフェストを更新 |
| Phase 5 | 結合検証 | クリーンな Windows 環境でインストールから起動、更新・失敗時動作まで確認 |

Phase 0 の基本設計と主要な既存保存先の初期調査は完了扱いとする。全書き込み処理の最終検索と保存先の詳細割り当ては Phase 1 の設計作業で完了させる。実装・Windows 実機検証・配布開始の承認を意味しない。

## 14. 関連ドキュメント

詳細仕様は以下を参照する。

- `docs/design/distribution/README.md`
- `docs/design/distribution/01-requirements.md`
- `docs/design/distribution/02-architecture.md`
- `docs/design/distribution/03-packaging.md`
- `docs/design/distribution/04-launcher.md`
- `docs/design/distribution/05-manifest.md`
- `docs/design/distribution/06-ci-cd.md`
- `docs/design/distribution/07-data-management.md`
- `docs/design/distribution/08-phase0-review.md`

本書は全体像と基本方針を示す概要設計書であり、個別仕様は各詳細設計書で管理する。両者に差異が生じた場合は、実装前に整合を取り、同じ仕様を参照する状態にする。
