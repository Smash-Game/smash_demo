# Smash CI/CD and Release Design

## 1. 目的

GitHub ActionsによってWindows向けクライアントのテスト、ビルド、署名、配布までを自動化する。

## 2. 基本方針

- GitHub Actionsを利用する。
- Windows x64向けにビルドする。
- PythonクライアントはNuitkaでコンパイルする。
- 成果物をZIP化する。
- SHA-256を計算する。
- Ed25519でマニフェストに署名する。
- R2へアップロードする。
- Workers/D1にリリース情報を登録する。

## 3. ブランチとタグ

| 操作 | 動作 |
|---|---|
| Pull Request | テスト・静的チェック |
| mainへのpush | CI・ビルド検証 |
| `debug-vX.Y.Z` タグ | デバッグ版リリース |
| 将来のstableタグ | 安定版リリース |

mainへのpushだけでデバッガー向け公開を行わない。

## 4. ビルドフロー

```text
Tag Push
   |
   v
GitHub Actions
   |
   v
Checkout
   |
   v
Install Dependencies
   |
   v
Run Tests
   |
   v
Build Windows Client
   |
   v
Package ZIP
   |
   v
Calculate SHA-256
   |
   v
Generate Manifest
   |
   v
Sign Manifest
   |
   v
Upload to R2
   |
   v
Register Release
   |
   v
Publish Release Channel
```

## 5. ビルド環境

- GitHub-hosted Windows runner
- Pythonバージョンはプロジェクト指定に固定
- 依存関係はロックファイル等で管理
- Nuitkaバージョンを固定
- ビルド成果物の再現性を可能な範囲で確保する

## 6. 成果物

```text
release/
├── smash-0.1.0-windows-x64.zip
├── manifest.json
└── manifest.sig
```

成果物には以下を含めない。

- `.git`
- `.env`
- API秘密情報
- 署名秘密鍵
- サーバー側ソースコード
- 開発用設定
- 不要なテストデータ

## 7. マニフェスト案

```json
{
  "schema_version": 1,
  "version": "0.1.0",
  "channel": "debug",
  "platform": "windows-x64",
  "package": {
    "filename": "smash-0.1.0-windows-x64.zip",
    "size": 123456789,
    "sha256": "GENERATED_SHA256",
    "object_key": "releases/0.1.0/windows-x64/smash.zip"
  },
  "minimum_launcher_version": "0.1.0",
  "published_at": "2026-12-09T00:00:00Z"
}
```

これは構造例であり、値はビルド時に生成する。

## 8. 署名鍵管理

- Ed25519秘密鍵はGitHub Actions Secrets等で保護する。
- 秘密鍵をリポジトリに保存しない。
- 公開鍵をLauncherに組み込む。
- 鍵ローテーション方法を設計する。
- 署名処理の実行権限を制限する。

## 9. R2アップロード

GitHub ActionsからR2へアップロードする。

R2アクセス用資格情報は専用の最小権限にする。

本番リリースに必要なSecretsは、保護されたEnvironmentに配置することを推奨する。

## 10. リリース公開

リリース公開は以下の順で行う。

1. ビルド
2. テスト
3. パッケージ検証
4. 署名
5. R2アップロード
6. D1登録
7. リリースチャンネル切り替え

公開前に成果物が完全に配置されていることを確認する。

## 11. 失敗時の扱い

- テスト失敗：公開しない。
- ビルド失敗：公開しない。
- 署名失敗：公開しない。
- アップロード失敗：公開しない。
- D1登録失敗：公開しない。
- チャンネル更新失敗：旧配信先を維持する。

## 12. Authenticode

AuthenticodeはWindows上で発行元を示すためのコード署名として扱う。

Ed25519によるマニフェスト署名とは目的が異なる。

正式な外部配布段階で導入を検討する。初期の限定テストでは、導入コストと証明書要件を確認して判断する。

## 13. 未決定事項

- Nuitkaの具体的なビルドオプション
- GitHub Actions workflow構成
- 署名鍵の生成・保管・ローテーション手順
- R2アップロード方式
- D1へのリリース登録方式
- Authenticode導入時期
- リリース承認フロー