# Smash Distribution System

## 1. 概要

本ディレクトリでは、SmashのWindows向けクライアント配布、招待制認証、自動更新、リリース管理およびセキュリティに関する設計を定義する。

配布対象は、招待されたデバッガーのみとする。デバッガーにGitHubリポジトリへのアクセス権を付与せず、コンパイル済みのクライアントを配布する。

本設計は、現在のPython/Pygameプロトタイプから将来的なUnity/C#への移行にも対応できるよう、ゲーム本体と配布システムを分離する。

## 2. 基本方針

- 対応OS：Windows
- 対象アーキテクチャ：Windows x64
- 配布対象：招待されたデバッガーのみ
- ソースコード：デバッガーには非公開
- ビルド：GitHub Actions
- クライアント配布：Cloudflare R2
- 認証・更新API：Cloudflare Workers
- データベース：Cloudflare D1
- パッケージ整合性：SHA-256
- マニフェスト署名：Ed25519
- 更新方式：専用Launcherによる完全自動更新
- ロールバック：自動および運営者による手動操作

## 3. 設計書一覧

| ファイル | 内容 |
|---|---|
| 01-architecture.md | システム全体構成 |
| 02-authentication.md | 招待・ユーザー・端末認証 |
| 03-cloud-api-and-database.md | Workers API・D1・R2 |
| 04-launcher-and-updater.md | Launcher・自動更新・ロールバック |
| 05-ci-cd-and-release.md | GitHub Actions・ビルド・リリース |
| 06-security.md | 暗号・鍵管理・脅威対策 |
| 07-operations-and-testing.md | 運用・監視・テスト |

## 4. 推奨読書順

1. 01-architecture.md
2. 02-authentication.md
3. 03-cloud-api-and-database.md
4. 04-launcher-and-updater.md
5. 05-ci-cd-and-release.md
6. 06-security.md
7. 07-operations-and-testing.md

## 5. 関連する既存設計書

- `../system-architecture.md`
- `../server-architecture.md`
- `../protocol-specification.md`
- `../test-strategy.md`
- `../directory-structure.md`

配布・認証システムとゲーム通信の仕様を変更する場合は、必要に応じて既存の設計書も更新する。

## 6. 現状と計画の区別

本ディレクトリの記述は、以下の区分で扱う。

- **決定済み**：採用する方針が決定している事項
- **計画**：採用方針に基づく実装予定
- **未決定**：詳細な仕様や数値を今後決定する事項

本設計書に記載されたAPI、テーブル、処理フローは、実装前の設計案を含む。実際の実装と一致していることを保証するものではない。

## 7. 設計変更時のルール

- 認証方式を変更した場合は `02-authentication.md` を更新する。
- API・DB・ストレージ構成を変更した場合は `03-cloud-api-and-database.md` を更新する。
- 更新・ロールバック方式を変更した場合は `04-launcher-and-updater.md` を更新する。
- ビルド・リリース方式を変更した場合は `05-ci-cd-and-release.md` を更新する。
- セキュリティ方針を変更した場合は `06-security.md` を更新する。
- 運用・テスト基準を変更した場合は `07-operations-and-testing.md` を更新する。

仕様変更に伴って複数の設計書に影響する場合は、関連する設計書を同時に更新する。