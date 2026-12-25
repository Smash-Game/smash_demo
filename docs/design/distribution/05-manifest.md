# 05 Manifest

## 基本スキーマ案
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
  "package": { "path": "builds/20261225-001/Smash-windows-x64.zip" },
  "entryPoint": "Smash.exe",
  "minimumLauncherVersion": "0.1.0"
}
```

全フィールドは必須。schemaVersion は整数、package はオブジェクト、その他は文字列。publishedAt は UTC の日時。値は例示であり実際のリリース情報ではない。

## 判定
- 初期チャネルは dev、対象は windows / x64。
- 更新の識別には version ではなく buildId を使う。buildId はビルドごとに一意。
- schemaVersion 非対応または minimumLauncherVersion 未満なら更新を開始せず案内する。
- version は表示用、commit はビルド元の追跡用。

## 配置と状態
`distribution/dev/latest.json` を最新情報とし、`package.path` は `distribution/dev/` からの相対パス。ZIP 配置完了後に latest.json を更新する。

`Game/install-state.json` は schemaVersion（1）、currentBuildId、previousBuildId（初回は null）、installedAt（UTC）を持つ。buildId の一致で更新要否を判定する。minimumLauncherVersion は数値の major.minor.patch 形式とする。

配布前の専門レビューは別途必要。
