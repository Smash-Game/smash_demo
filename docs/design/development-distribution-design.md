# 開発版パッケージ配布設計

## 1. 目的

本書は、Smash の開発版を開発者・テスターが利用できる形でパッケージ化し、継続的に配布・更新するための基本設計を定義する。

本配布環境は開発・検証用途であり、一般ユーザー向けの正式リリース環境ではない。したがって、現段階では一般公開を目的とした配布サイトやランチャーの公開ページは構築しない。

## 2. 基本方針

- 配布対象は Windows 10 / 11、x64 とする。
- ゲーム本体は既存の Python 実装を対象とし、PyInstaller の `onedir` 形式でパッケージ化する。
- 配布物は ZIP アーカイブとする。
- ランチャーは C# / WPF、.NET 10 LTS を用いて開発する。
- 配布チャネルは当面 `dev` のみとする。
- 配布先ストレージには Cloudflare R2 を使用する。
- CI/CD には GitHub Actions を使用する。
- GitHub Pages、Cloudflare Pages、Workers、D1 は現段階では使用しない。
- Unity / C# への移行は将来の選択肢とし、今回の配布基盤では先取りして複雑な抽象化を導入しない。

## 3. 全体構成

```text
開発者
  |
  | push / workflow dispatch
  v
GitHub Actions
  |
  | build・package・検証
  v
ZIP package
  |
  | upload
  v
Cloudflare R2
  |
  | latest.json / package
  v
Smash Launcher
  |
  | download・展開・起動
  v
Smash Game
```

GitHub Actions がビルドとパッケージ作成を行い、生成物を Cloudflare R2 に配置する。ランチャーは R2 上のマニフェストを参照し、利用可能なビルドの確認、ダウンロード、インストール、起動を行う。

## 4. 配布物

### 4.1 ゲームパッケージ

- 形式: ZIP
- パッケージ方式: PyInstaller `onedir`
- 対象プラットフォーム: `windows`
- 対象アーキテクチャ: `x64`
- エントリーポイント: `Smash.exe`

`onedir` を採用し、実行ファイルと依存ファイルをディレクトリ単位でまとめる。単一実行ファイル形式への変更は、必要性が明確になった段階で再検討する。

### 4.2 バージョン識別

各ビルドには一意な `buildId` を付与する。ランチャーはバージョン文字列だけで更新要否を判断せず、`buildId` の一致を基準にする。

## 5. 配布ストレージ構成

Cloudflare R2 上の基本構成を次のとおりとする。

```text
distribution/
└── dev/
    ├── latest.json
    └── builds/
        └── <buildId>/
            └── Smash-windows-x64.zip
```

- `latest.json` は `dev` チャネルで現在配布するビルドを示す。
- 各ビルドの ZIP は `buildId` ごとの固定パスに保存する。
- 既存ビルドの ZIP は上書きしない。
- ZIP のアップロード完了後、最後に `latest.json` を更新する。
- 古いビルドの保持・削除方針は運用開始前に確定する。少なくとも現在利用中のビルドを参照不能にする削除は行わない。

## 6. マニフェスト

`latest.json` のスキーマは `schemaVersion: 1` とする。

```json
{
  "schemaVersion": 1,
  "channel": "dev",
  "version": "0.1.0",
  "buildId": "一意なビルド識別子",
  "commit": "Git commit SHA",
  "platform": "windows",
  "architecture": "x64",
  "publishedAt": "2026-12-25T00:00:00Z",
  "package": {
    "path": "builds/<buildId>/Smash-windows-x64.zip"
  },
  "entryPoint": "Smash.exe",
  "minimumLauncherVersion": "0.1.0"
}
```

`package.path` はチャネルルートからの相対パスとする。日時は UTC の ISO 8601 形式とする。

マニフェストの必須項目、型、許容値、未知の `schemaVersion` の扱いは詳細設計書で定義する。ランチャーは解釈できないスキーマを推測で処理せず、更新を中断して利用者にエラーを通知する。

## 7. ランチャーの責務

ランチャーは以下を担当する。

1. `dev` チャネルのマニフェスト取得
2. 利用可能なビルドとインストール済みビルドの比較
3. パッケージのダウンロード
4. 一時領域への展開
5. 展開結果の確認
6. インストール先への配置
7. ゲームの起動
8. ログの保存
9. 前回ビルドへの復帰に必要な情報の保持

初期段階では差分更新、ランチャー自身の自動更新、複数チャネル切り替え UI は実装対象外とする。

## 8. ローカル保存先

ユーザー単位のデータ保存先は `%LOCALAPPDATA%\Smash\` とする。

```text
%LOCALAPPDATA%/
└── Smash/
    ├── Launcher/
    ├── Game/
    │   ├── builds/
    │   ├── staging/
    │   └── install-state.json
    ├── Data/
    │   ├── settings/
    │   ├── progress/
    │   ├── replays/
    │   └── backups/
    └── Logs/
```

- `Launcher/`: ランチャー関連ファイル
- `Game/builds/`: インストール済みビルド
- `Game/staging/`: ダウンロード・展開中の一時データ
- `Game/install-state.json`: インストール状態
- `Data/`: 設定、進行状況、リプレイ等のユーザーデータ
- `Logs/`: ランチャーおよびゲームのログ

開発中に使用している `.local/` のデータは自動移行しない。移行が必要になった場合は、対象データと移行手順を別途定義する。

アンインストール時は、ゲーム本体とランチャーを削除対象とし、`Data/` は利用者のデータとして既定では保持する。

## 9. インストール・更新の基本フロー

1. ランチャーが `latest.json` を取得する。
2. マニフェストのスキーマと必須項目を検証する。
3. `buildId` をインストール済み状態と比較する。
4. 未インストールまたは更新が必要な場合、ZIP を `staging/` にダウンロードする。
5. ZIP を一時ディレクトリに展開する。
6. 展開内容とエントリーポイントを確認する。
7. 新しいビルドを `Game/builds/<buildId>/` に配置する。
8. `install-state.json` を更新する。
9. ゲームを起動する。

ダウンロードや展開に失敗した場合は、既存の利用可能なビルドを維持し、不完全なビルドを現在のビルドとして扱わない。

## 10. インストール状態

`install-state.json` は `schemaVersion` を持つ JSON とする。

```json
{
  "schemaVersion": 1,
  "currentBuildId": "現在のビルドID",
  "previousBuildId": null,
  "installedAt": "2026-12-25T00:00:00Z"
}
```

`currentBuildId` は現在利用するビルドを示す。`previousBuildId` は復帰候補がある場合に設定する。日時は UTC の ISO 8601 形式とする。

## 11. CI/CD

GitHub Actions の責務は以下とする。

- 対象ブランチ・手動実行条件に基づくビルド開始
- Python 依存関係のセットアップ
- ゲームのパッケージ作成
- パッケージ内容の検証
- ZIP 作成
- `buildId` とマニフェスト情報の生成
- ZIP を R2 のビルド固有パスへアップロード
- 最後に `latest.json` を更新

ビルド成果物の作成と配布先への公開処理を分け、ビルドや検証に失敗した場合は `latest.json` を更新しない。

## 12. 開発・運用上の前提

- 本環境は開発・検証用であり、本番環境ではない。
- 現時点で一般ユーザー向けの公開は行わない。
- 配布対象者と R2 オブジェクトへのアクセス範囲は、運用開始前に別途確定する。
- 配布物の保持期間、古いビルドの整理方法、障害時の再公開手順は運用設計で定義する。
- 本書は全体方針を示す概要設計書であり、実装時の詳細な仕様は `docs/design/distribution/` 配下の詳細設計書を正とする。

## 13. 実装フェーズ

| Phase | 内容 | 完了条件 |
|---|---|---|
| Phase 0 | 要件・設計の確定 | 概要設計と詳細設計の整合、未決事項の明示 |
| Phase 1 | ローカルデータ保存先の整理 | ユーザーデータと実行ファイルの保存先が分離される |
| Phase 2 | ゲームのパッケージ化 | Windows x64 の ZIP を再現可能に生成できる |
| Phase 3 | ランチャー実装 | 取得・更新・起動・失敗時の復帰が動作する |
| Phase 4 | CI/CD・R2連携 | ビルド成果物とマニフェストを順序どおりに配布できる |
| Phase 5 | 結合検証 | クリーン環境でインストールから起動まで確認できる |

各 Phase は、設計確認・実装・テスト・レビューを分けて進める。Phase 0 の設計確定は、実装および Windows 実機での動作確認が完了したことを意味しない。

## 14. 関連ドキュメント

詳細な仕様は以下を参照する。

- `docs/design/distribution/README.md`
- `docs/design/distribution/01-requirements.md`
- `docs/design/distribution/02-architecture.md`
- `docs/design/distribution/03-manifest.md`
- `docs/design/distribution/04-launcher.md`
- `docs/design/distribution/05-storage.md`
- `docs/design/distribution/06-ci-cd.md`
- `docs/design/distribution/07-operations.md`
- `docs/design/distribution/08-phase0-review.md`

詳細設計と本書に差異が生じた場合は、差異を解消してから実装に進む。本書は全体像と基本方針を示し、個別仕様は各詳細設計書で管理する。
