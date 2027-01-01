# 06 CI/CD

## 構成

GitHub Actions でテスト・ビルド・配布を行い、Cloudflare R2 に配布物を保存する。初期段階では GitHub Pages、Cloudflare Pages、Workers、D1 は使用しない。

## 実行条件

- 通常のコミット・Pull Request：既存の CI 方針に従ってテストを実行する。
- 配布：GitHub Actions の手動実行（`workflow_dispatch`）を基本とする。
- 配布対象ブランチ：`package` を基本とする。
- 配布対象コミット：手動実行時に指定する。実行時に対象 SHA が存在し、`package` ブランチ上の許可された履歴に属することを検証する。
- 配布権限：Actions の実行権限と R2 書き込み権限を分離し、必要最小限にする。具体的な Repository / Environment 設定は実装前に確認する。
- 調査時点で GitHub API は `package` ブランチを `protected=false` と報告している。配布ワークフローを有効化する前に、ブランチ保護または ruleset による直接 push・force push・レビュー要件を確定する。

## 配布工程

1. 手動実行パラメータと対象コミットを検証
2. 対象コミットを checkout
3. Windows x64 / Python 3.11 のビルド環境を準備
4. 対象 lock file からハッシュ検証付きで依存関係をインストール（lock 外の追加インストールは禁止）
5. lock file と依存定義の整合性を検査
6. テストを実行
7. PyInstaller でビルド
8. 配布物の構成・エントリーポイント・必要ファイルを検証
9. ZIP を生成
10. ZIP の SHA-256 とファイルサイズを計算し、配布メタデータを生成
11. ビルド固有パスへ ZIP をアップロード
12. ZIP のアップロード成功後に `latest.json` を最後に更新

ZIP のアップロード前または途中で失敗した場合、`latest.json` は更新しない。既存の `latest.json` を維持する。ビルドごとに `buildId`、`version`、`commit`、公開日時、Actions 実行情報、配布物のハッシュとサイズを追跡可能にする。

## セキュリティ・失敗時の扱い

- R2 の認証情報は GitHub Actions の Secret / Environment 等で管理し、リポジトリや配布物に含めない。
- R2 への書き込みはビルド固有 ZIP と `latest.json` に必要な範囲に限定する。
- ZIP は不変のビルド固有パスへ配置し、既存 ZIP の上書きを禁止する。
- `latest.json` は ZIP 配置成功後にのみ更新する。
- 配布工程の再実行で既存 `buildId` と衝突した場合は、既存ファイルを上書きせず失敗として扱う。
- 誤配布時の復旧は、検証済みの既存ビルドを指す `latest.json` に戻す手順を運用仕様として別途定義する。

## 未確定

- Python、pip、pip-tools、PyInstaller、pygame-ce、msgpack 等の完全な固定バージョンと、Windows x64 / Python 3.11 用 lock file の生成・コミット。
- lock file のハッシュ検証付きインストール、lock と直接依存定義の整合性を検査する CI 実装。
- Actions workflow の具体的なジョブ構成、Runner バージョン、キャッシュ方針。
- R2 の実環境設定、アクセス制御、認証情報の保存先。
- ビルド ID の生成規則と再実行時の衝突回避。
- R2 上の古いビルドの保持期間・削除方針。
- 配布前レビューと配布開始の承認。

実装・配布は未実施。
