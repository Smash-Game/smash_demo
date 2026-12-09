# Smash Cloud API and Database Design

## 1. 目的

Cloudflare Workers、D1、R2を利用した認証・配布APIの設計を定義する。

## 2. 採用サービス

| サービス | 用途 |
|---|---|
| Workers | API |
| D1 | 認証・端末・リリース情報 |
| R2 | 配布ファイル |
| Workers Secrets | API秘密情報・署名関連情報 |

Cloudflare Freeプランを初期運用の基本とする。実際の利用量と最新の料金・制限を確認してから本番運用する。

## 3. Workers API

### 認証

- `POST /api/v1/auth/redeem`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/device/register`
- `POST /api/v1/device/revoke`

### リリース

- `GET /api/v1/releases/latest`
- `GET /api/v1/releases/{version}`

### ダウンロード

- `POST /api/v1/download/token`

### ゲーム接続認証

- `POST /api/v1/game/session`

上記は設計段階のAPI案であり、実際のリクエスト・レスポンス仕様は実装前にOpenAPI等で確定する。

## 4. D1データモデル案

### debuggers

| Column | Type | 説明 |
|---|---|---|
| id | TEXT | 主キー |
| display_name | TEXT | 表示名 |
| status | TEXT | active / suspended / revoked |
| created_at | TEXT | 登録日時 |

### invites

| Column | Type | 説明 |
|---|---|---|
| id | TEXT | 主キー |
| code_hash | TEXT | 招待コードのハッシュ |
| debugger_id | TEXT | 利用者ID（未使用時NULL） |
| expires_at | TEXT | 有効期限 |
| used_at | TEXT | 使用日時 |
| created_at | TEXT | 発行日時 |

### devices

| Column | Type | 説明 |
|---|---|---|
| id | TEXT | 主キー |
| debugger_id | TEXT | 利用者ID |
| device_name | TEXT | 端末名 |
| status | TEXT | active / revoked |
| token_version | INTEGER | トークン世代 |
| created_at | TEXT | 登録日時 |
| last_seen_at | TEXT | 最終利用日時 |

### releases

| Column | Type | 説明 |
|---|---|---|
| id | TEXT | 主キー |
| version | TEXT | バージョン |
| channel | TEXT | debug / stable |
| platform | TEXT | windows-x64 |
| object_key | TEXT | R2オブジェクトキー |
| manifest_key | TEXT | マニフェストキー |
| sha256 | TEXT | パッケージハッシュ |
| size_bytes | INTEGER | サイズ |
| status | TEXT | draft / published / revoked |
| published_at | TEXT | 公開日時 |

### release_channels

| Column | Type | 説明 |
|---|---|---|
| channel | TEXT | 主キー |
| release_id | TEXT | 現在の配信リリース |
| updated_at | TEXT | 更新日時 |

### audit_logs

| Column | Type | 説明 |
|---|---|---|
| id | TEXT | 主キー |
| actor_id | TEXT | 操作者 |
| action | TEXT | 操作内容 |
| target_id | TEXT | 対象ID |
| created_at | TEXT | 発生日時 |

必要に応じて追加する項目は、実装前に用途と保存期間を確認する。

## 5. DB制約・インデックス

実装時に以下を設定する。

- 各テーブルの主キー
- 外部キー
- 招待コードハッシュの一意制約
- リリースバージョンとチャンネルの一意制約
- device debugger_idの検索用インデックス
- releasesのchannel/status検索用インデックス
- audit_logsのcreated_at検索用インデックス

実際の一意制約は、同一バージョンの再ビルドを許容するかなどの運用方針を確定してから決める。

## 6. R2構成案

```text
smash-distribution/
├── releases/
│   └── 0.1.0/
│       └── windows-x64/
│           └── smash.zip
└── manifests/
    └── 0.1.0/
        ├── manifest.json
        └── manifest.sig
```

R2バケットは非公開とする。

直接公開URLをデバッガーに配布しない。

## 7. ダウンロードフロー

1. LauncherがWorkersにアクセスする。
2. Workersがアクセストークンを検証する。
3. D1で利用者と端末の状態を確認する。
4. 指定リリースへのアクセス権を確認する。
5. 短時間有効なダウンロードURLを発行する。
6. LauncherがR2からダウンロードする。
7. Launcherが署名とSHA-256を検証する。

署名対象とダウンロードURLは分離する。

## 8. リリース管理

リリースチャンネルは初期段階では `debug` を利用する。

将来的に安定版を配布する場合は `stable` を追加する。

リリース公開と配信先変更は別操作として扱う。

## 9. 運用上の注意

- R2バケットを公開しない。
- APIのレート制限を設定する。
- DBのバックアップ・復旧方針を決める。
- 監査ログに秘密情報を保存しない。
- Cloudflareの最新料金・利用上限を定期確認する。

## 10. 未決定事項

- 実際のAPIスキーマ
- DBマイグレーション方式
- リリースの再ビルド時の扱い
- 監査ログ保存期間
- ダウンロードURL有効期間
- R2オブジェクトの保持期間
- 管理者向け操作画面の有無