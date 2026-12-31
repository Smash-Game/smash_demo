# 05 Manifest

## 基本スキーマ

`distribution/dev/latest.json` は、現在配布するビルドを一意に示す。schemaVersion 1 の全フィールドを必須とする。

```json
{
  "schemaVersion": 1,
  "channel": "dev",
  "version": "0.3.0",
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

値は形式例であり、実際の配布ビルドを示すものではない。

## フィールド定義

| フィールド | 型 | 定義 |
|---|---|---|
| `schemaVersion` | integer | マニフェスト形式のバージョン。初期値は `1` |
| `channel` | string | 初期値は `dev` |
| `version` | string | 表示用ゲームバージョン |
| `buildId` | string | ビルドごとに一意な識別子 |
| `commit` | string | ビルド元 Git commit SHA |
| `platform` | string | 初期値は `windows` |
| `architecture` | string | 初期値は `x64` |
| `publishedAt` | string | UTC の ISO 8601日時 |
| `package.path` | string | `distribution/dev/` からの相対オブジェクトパス |
| `package.sha256` | string | ZIP 全体の SHA-256。小文字16進数64文字 |
| `package.sizeBytes` | integer | ZIP のバイト単位のサイズ。正の整数 |
| `entryPoint` | string | パッケージ内の起動ファイル。初期値は `Smash.exe` |
| `minimumLauncherVersion` | string | Launcher の最低対応バージョン。major.minor.patch の3数値形式 |

## 検証・判定規則

- 未知または未対応の `schemaVersion`、必須フィールドの欠落、型違い、不正な値を検出した場合は更新を中断する。
- `channel`、`platform`、`architecture` は Launcher が対象とする値と完全一致すること。
- 更新の識別には `version` ではなく `buildId` を使う。`buildId` は同一チャネル内で再利用しない。
- `minimumLauncherVersion` は各数値要素を整数として比較する。文字列の辞書順では比較しない。現在の Launcher バージョンが下回る場合は更新を開始しない。
- `package.path` は `distribution/dev/` を基準とする相対パスに限定する。絶対パス、URL scheme、クエリ、フラグメント、空要素、`.` / `..` のパス要素、バックスラッシュを拒否し、チャネル配下の許可されたビルドパスであることを確認する。
- ダウンロード前に `sizeBytes` が正の整数であることを確認する。ダウンロード完了後、実ファイルサイズと `sizeBytes`、SHA-256 と `sha256` の両方を照合する。不一致の場合は展開せず削除する。
- ZIP 展開時は各エントリの展開先が staging ルート配下に収まることを検証し、パストラバーサルを防止する。
- `version` は表示用、`commit` はビルド元の追跡用であり、いずれも更新有無の判定には使わない。

## 配置とインストール状態

- `distribution/dev/latest.json` を最新情報とする。
- ZIP は `distribution/dev/builds/<buildId>/Smash-windows-x64.zip` に配置する。
- ZIP のアップロードと検証が完了した後、最後に `latest.json` を更新する。
- `Game/install-state.json` は `schemaVersion`（1）、`currentBuildId`、`previousBuildId`（初回は null）、`installedAt`（UTC）を持つ。
- インストール状態ファイルが破損・不整合の場合、存在しないビルドを起動中と推測せず、実ファイルとビルドメタデータを検査して復旧または再インストールを案内する。

## 未確定事項

- buildId の具体的な生成規則。
- SHA-256 とサイズの計算・マニフェスト生成を行う CI ジョブの実装。
- R2 のアクセス制御と配布対象者。
- Manifest の専門レビュー。

実装・配布は未実施。
