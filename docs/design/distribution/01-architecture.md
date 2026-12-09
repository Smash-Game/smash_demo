# Smash Distribution System Architecture

## 1. 目的

SmashのWindowsクライアントを、招待されたデバッガーに安全かつ自動的に配布するための全体構成を定義する。

本システムでは、ゲーム本体、配布基盤、認証基盤、ゲームサーバーを分離する。

## 2. 基本方針

- デバッガーにGitHubリポジトリを公開しない。
- クライアントはコンパイル・パッケージ化して配布する。
- Launcherが認証、更新確認、ダウンロード、起動を担当する。
- 配布ファイルはCloudflare R2に保存する。
- APIはCloudflare Workersで提供する。
- 認証・端末・リリース情報はCloudflare D1で管理する。
- ゲーム通信は既存のゲームサーバーを利用する。

## 3. システム構成

### 3.1 コンポーネント

| コンポーネント | 技術 | 責務 |
|---|---|---|
| ソース管理 | GitHub | ソースコード管理 |
| CI/CD | GitHub Actions | テスト・ビルド・リリース |
| クライアントビルド | Nuitka | Pythonクライアントのコンパイル |
| API | Cloudflare Workers | 認証・更新・配布制御 |
| DB | Cloudflare D1 | 招待・端末・リリース管理 |
| ストレージ | Cloudflare R2 | クライアント配布ファイル |
| Launcher | Windowsアプリ | 認証・更新・ゲーム起動 |
| Game Server | さくらVPS | UDPによるゲーム通信 |

### 3.2 全体構成

```text
Developer
   |
   v
GitHub Repository
   |
   v
GitHub Actions
   |
   +-- Tests
   |
   +-- Windows Build
   |
   +-- Package
   |
   +-- SHA-256
   |
   +-- Ed25519 Manifest Signature
   |
   v
Cloudflare R2
   |
   v
Cloudflare Workers <----> Cloudflare D1
   |
   v
Debugger's Launcher
   |
   +-- Authentication
   |
   +-- Update Check
   |
   +-- Download
   |
   +-- Signature Verification
   |
   +-- Hash Verification
   |
   +-- Install
   |
   v
Smash Client
   |
   v
Sakura VPS Game Server
```

## 4. 責務の分離

### GitHub

- ソースコードの管理
- Pull Requestとレビュー
- CI/CDの実行
- ビルド成果物の生成

GitHubへのアクセス権は開発メンバーに限定する。

### Cloudflare Workers

- 招待コードの検証
- 端末認証
- 端末の利用停止確認
- リリース情報の提供
- ダウンロード権限の検証
- 短時間有効なダウンロードURLの発行

### Cloudflare D1

- デバッガー情報
- 招待情報
- 端末情報
- リリース情報
- リリースチャンネル
- 操作履歴

### Cloudflare R2

- Windows向け配布パッケージ
- リリースマニフェスト
- 署名ファイル

バケットは非公開とする。

### Launcher

- デバッガー認証
- 端末登録
- 更新確認
- ダウンロード
- 署名検証
- ハッシュ検証
- バージョン管理
- ゲーム起動
- 起動失敗時のロールバック

### Game Server

- UDP接続
- セッション管理
- ルーム管理
- ゲーム状態の管理
- ゲーム進行

配布システムとは独立して運用する。

## 5. ゲーム通信との分離

Launcherによる認証とゲームサーバーへの接続認証は別の責務とする。

現在のゲーム通信プロトコルに存在するHELLOは、ユーザー認証を保証するものではない。

将来的にはWorkersで発行したゲーム接続用トークンを、ゲームサーバー側で検証できる仕組みを導入する。

具体的な方式は `02-authentication.md` を参照する。

## 6. 配布対象

- Windows 10/11 x64を初期対象とする。
- デバッガーは招待制とする。
- ゲーム本体とLauncherを分離する。
- 配布物にGit管理情報、秘密鍵、環境変数、サーバー側ソースコードを含めない。

## 7. 将来の拡張

将来的なUnity/C#移行時にも、以下の構成は可能な限り維持する。

- Workers API
- D1データモデル
- R2ストレージ
- 招待・端末認証
- マニフェスト署名
- Launcherによる更新管理

ゲーム本体のビルド方式は移行時に再設計する。

## 8. 現状

本構成は設計方針であり、Cloudflareリソース、Launcher、配布API、認証機能は未実装である。