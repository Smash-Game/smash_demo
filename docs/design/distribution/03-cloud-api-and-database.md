# Smash Cloud API・データベース設計

## 1. 目的

Smashの配布システムにおいて、Cloudflare Workersを利用した認証・配布APIと、Cloudflare D1を利用したデータ管理方式を定義する。

本システムでは、Launcher認証、端末管理、ゲーム接続チケット発行、リリース管理をCloudflare側で提供する。

## 2. 採用構成

| 構成要素 | 技術 | 用途 |
|---|---|---|
| API | Cloudflare Workers | 認証・配布API |
| DB | Cloudflare D1 | 利用者・端末・リリース管理 |
| ストレージ | Cloudflare R2 | 配布ファイル |
| API通信 | HTTPS | Launcher・管理処理 |
| データ形式 | JSON | APIリクエスト・レスポンス |

Workersはゲームプレイ中のQUIC通信を中継しない。

ゲーム通信はLauncherからGameServerへ直接接続する。

## 3. API共通仕様

### 3.1 基本ルール

- APIベースパスは `/api/v1/` とする。
- 通信はHTTPSを必須とする。
- データ形式はJSONとする。
- 日時はUTCのISO 8601形式とする。
- 認証が必要なAPIではAccess Tokenを使用する。
- エラーには機械判定可能なコードを含める。
- API仕様は実装前にOpenAPIで定義する。
- トークンや秘密情報をログに出力しない。

### 3.2 成功レスポンス形式

```json
{
  "success": true,
  "data": {},
  "request_id": "request-identifier"
}
```

### 3.3 エラーレスポンス形式

```json
{
  "success": false,
  "error": {
    "code": "INVALID_REQUEST",
    "message": "The request is invalid."
  },
  "request_id": "request-identifier"
}
```

`request_id` は問い合わせ・障害調査に使用する。

内部の例外情報、秘密情報、署名鍵情報などはクライアントに返さない。

## 4. API一覧

| Method | Endpoint | 認証 | 用途 |
|---|---|---|---|
| POST | `/api/v1/auth/redeem` | 不要 | 招待コード検証・利用者登録 |
| POST | `/api/v1/auth/challenge` | Refresh Tokenまたはredeem proof | 端末署名用nonce発行 |
| POST | `/api/v1/device/register` | Redeem proofまたはAccess Token + 端末署名 | 端末公開鍵の登録 |
| POST | `/api/v1/auth/refresh` | Refresh Token + 端末署名 | トークン更新 |
| POST | `/api/v1/device/revoke` | Access Token | 端末失効 |
| GET | `/api/v1/releases/latest` | Access Token | 最新リリース取得 |
| GET | `/api/v1/releases/{version}` | Access Token | 特定バージョン取得 |
| POST | `/api/v1/download/token` | Access Token | ダウンロード用トークン発行 |
| POST | `/api/v1/game/session` | Access Token | ゲーム接続チケット発行 |

管理者専用の招待発行・失効・リリース管理APIは、初期実装では管理者による手動運用を基本とする。

## 5. 認証API

### 5.1 POST `/api/v1/auth/redeem`

招待コードを利用して初回認証を行う。

リクエスト例：

```json
{
  "invite_code": "INVITE-CODE",
  "device_name": "Windows PC"
}
```

処理：

1. 招待コードを受け取る。
2. ハッシュ値を用いて招待情報を検索する。
3. 有効期限・使用状態・失効状態を確認する。
4. 利用者情報を作成または紐付ける。
5. 利用者登録または既存利用者との紐付けを確定する。
6. 招待コードを使用済みにする。
7. 端末登録用の短期・単回redeem proof（有効期限5分）を返す。

`auth/redeem`は端末登録を行わない。端末登録は次の`device/register`で実施する。招待の消費と利用者登録は同一トランザクションで確定する。redeem proofは利用者IDに紐付け、5分で失効し、1回だけ使用可能とする。

招待コードは128 bit以上のCSPRNGで生成し、有効期限は7日、使用回数は1回とする。

招待コードの検証にはレート制限を設ける。

### 5.2 POST `/api/v1/auth/challenge`

Refreshまたは端末登録に必要な署名nonceを発行する。nonceはCSPRNGで生成し、有効期限60秒・単回使用とする。利用者・端末・用途に紐付け、使用済みnonceを再利用できないようにする。

### 5.3 POST `/api/v1/auth/refresh`

Refresh Tokenと端末固有秘密鍵のProof of Possession署名を用いてトークンを更新する。

リクエスト例：

```json
{
  "refresh_token": "REFRESH-TOKEN"
}
```

処理：

1. Refresh Tokenのハッシュを検証する。
2. `device_id`に紐付く公開鍵で要求署名を検証する。
3. 署名対象のnonce・timestamp・要求本文ハッシュを検証し、nonce再利用を拒否する。
4. 端末の有効状態を確認する。
5. トークンの有効期限と未使用状態を確認する。
6. 古いRefresh Tokenを使用済みにする。
7. 新しいAccess TokenとRefresh Tokenを発行する。

Refresh Tokenの有効期限は30日とする。

更新時には必ずローテーションを行う。

使用済みRefresh Tokenの再利用を検出した場合、該当するトークンファミリーを失効させる。

## 6. 端末管理API

### 6.1 POST `/api/v1/device/register`

端末固有の公開鍵を登録し、端末IDを発行する。初回登録が成功した場合、このAPIがAccess Token（15分）とRefresh Token（30日）を発行する。初回登録では`auth/redeem`が返した短期・単回proofを提示する。追加端末登録では既存端末のAccess Tokenと端末署名を要求する。

端末登録時にはEd25519公開鍵、鍵アルゴリズム、端末名を保存する。署名対象はHTTPメソッド、正規化パス、要求本文SHA-256、timestamp、nonceを含む固定形式とし、サーバーはnonceの未使用・60秒以内の有効性を検証する。秘密鍵はクライアントから送信・保存せず、Windows DPAPIで保護する。

1利用者につき有効端末は最大2台とする。

3台目の登録要求は拒否する。

端末IDを本人認証の証明として扱わない。

### 6.2 POST `/api/v1/device/revoke`

端末を失効させる。

処理：

1. 操作者の認証・権限を確認する。
2. 対象端末の所有関係を確認する。
3. 端末状態を失効にする。
4. 関連するRefresh Tokenを失効させる。
5. 監査ログを記録する。
6. GameServer向け失効情報に反映する。

他人の端末を失効させる操作は禁止する。

管理者による操作は別途管理者権限で制御する。

## 7. リリースAPI

### 7.1 GET `/api/v1/releases/latest`

指定チャンネルの最新リリース情報を取得する。

初期実装では `debug` チャンネルを使用する。

レスポンス例：

```json
{
  "success": true,
  "data": {
    "version": "1.0.0",
    "channel": "debug",
    "manifest_url": "https://example.invalid/manifest.json",
    "signature_url": "https://example.invalid/manifest.sig",
    "published_at": "2026-12-09T00:00:00Z"
  },
  "request_id": "request-identifier"
}
```

### 7.2 GET `/api/v1/releases/{version}`

指定バージョンのリリース情報を取得する。

リリース済みバージョンは不変とする。

同一バージョンの成果物を上書きしてはならない。

## 8. ダウンロードAPI

### 8.1 POST `/api/v1/download/token`

認証済みLauncherに対して、配布ファイル取得用の期限付きアクセス情報を発行する。

ダウンロードURLは長期間有効な公開URLにしない。

期限付きURLまたは同等の短期アクセス方式を使用する。

URLの有効期限、対象ファイル、利用者を適切に制限する。

ダウンロードトークンをログに出力しない。

### 8.2 ファイル検証

Launcherはダウンロード後に以下を検証する。

1. Manifest署名
2. Manifest内のファイル情報
3. ファイルサイズ
4. SHA-256

検証に失敗したファイルは起動対象にしない。

## 9. ゲーム接続チケットAPI

### 9.1 POST `/api/v1/game/session`

認証済みLauncherに対してゲーム接続チケットを発行する。

チケット仕様：

| 項目 | 仕様 |
|---|---|
| 形式 | JWS |
| 署名方式 | Ed25519 |
| 有効期限 | 60秒 |
| 使用回数 | 1回 |
| 一意識別子 | jti |
| 署名鍵 | Manifest署名鍵とは別 |

必須クレーム：

- `iss`
- `aud`
- `sub`
- `device_id`
- `jti`
- `iat`
- `exp`
- `kid`

`aud` は接続先のGameServerまたは環境を指定する。

チケットはQUIC Stream上でGameServerへ送信する。

平文UDPでチケットを送信してはならない。

### 9.2 GameServerとの責務分離

Workersはチケットを発行する。

GameServerはチケットを検証する。

GameServerは署名検証と失効状態の確認が完了するまで、セッションやルームを生成しない。

ゲームパケットごとにWorkersやD1へ問い合わせない。

## 10. 失効情報API

GameServer専用の`GET /api/v1/internal/game/revocations`で署名付き失効情報を提供する。このAPIはGameServer専用サービス資格情報で保護し、Launcher用Access Tokenでは利用できない。取得APIはGameServer専用の認証資格情報（mTLSまたは短期ローテーション可能なサービス資格情報）で保護し、一般Launcherからアクセスできないようにする。レスポンス本文はEd25519で署名し、`kid`、`issued_at`、`expires_at`、単調増加する`version`または`sequence`を含める。GameServerは認証と署名の両方を検証し、古いversionへの巻き戻しを拒否する。

GameServerは60秒間隔で取得する。

失効情報の取得に5分間失敗した場合、新規認証を拒否する。

失効情報には以下を含める。

- 対象debugger_idまたはdevice_id
- 失効日時
- データ更新日時
- 署名鍵ID
- データの有効期限

失効情報は署名を検証してから適用する。

## 11. D1データベース設計

### 11.1 debuggerテーブル

利用者情報を管理する。

| カラム | 用途 |
|---|---|
| id | debugger_id |
| status | 利用者状態 |
| created_at | 登録日時 |
| updated_at | 更新日時 |

### 11.2 invitesテーブル

招待コードを管理する。

| カラム | 用途 |
|---|---|
| id | 招待ID |
| code_hash | 招待コードのハッシュ |
| expires_at | 有効期限 |
| used_at | 使用日時 |
| revoked_at | 失効日時 |
| created_at | 発行日時 |

### 11.3 devicesテーブル

端末情報を管理する。

| カラム | 用途 |
|---|---|
| id | device_id |
| debugger_id | 利用者ID |
| device_name | 端末名 |
| public_key | 端末固有Ed25519公開鍵 |
| key_algorithm | 公開鍵アルゴリズム |
| status | 端末状態 |
| created_at | 登録日時 |
| last_seen_at | 最終利用日時 |
| revoked_at | 失効日時 |

### 11.4 refresh_tokensテーブル

Refresh Tokenを管理する。

| カラム | 用途 |
|---|---|
| id | レコードID |
| device_id | 端末ID |
| token_hash | トークンのハッシュ |
| family_id | トークンファミリーID |
| expires_at | 有効期限 |
| used_at | 使用日時 |
| revoked_at | 失効日時 |
| created_at | 作成日時 |

### 11.5 auth_noncesテーブル

端末署名に使用するnonceを管理する。

| カラム | 用途 |
|---|---|
| id | nonceレコードID |
| device_id | 対象端末ID |
| nonce_hash | nonceのハッシュ |
| purpose | registerまたはrefresh |
| expires_at | 有効期限 |
| used_at | 使用日時 |
| created_at | 発行日時 |

nonce平文は必要な応答時のみ返し、D1にはハッシュを保存する。使用時は未使用・期限内を条件付きUPDATEで一度だけ消費する。

### 11.6 releasesテーブル

リリース情報を管理する。

| カラム | 用途 |
|---|---|
| id | リリースID |
| version | バージョン |
| manifest_path | Manifestの保存先 |
| signature_path | 署名ファイルの保存先 |
| status | リリース状態 |
| published_at | 公開日時 |
| created_at | 登録日時 |

### 11.7 release_channelsテーブル

チャンネルとリリースの紐付けを管理する。

| カラム | 用途 |
|---|---|
| id | レコードID |
| channel | チャンネル名 |
| release_id | リリースID |
| updated_at | 更新日時 |

### 11.8 audit_logsテーブル

重要操作を記録する。

| カラム | 用途 |
|---|---|
| id | ログID |
| actor_id | 操作者ID |
| action | 操作内容 |
| target_type | 対象種別 |
| target_id | 対象ID |
| created_at | 操作日時 |

監査ログの保存期間は180日とする。

秘密情報は記録しない。

## 12. データ整合性

以下の制約を設ける。

- debugger_idは一意とする。
- device_idは一意とする。
- 同一利用者の有効端末数を2台以下にする。
- 同一招待コードを複数回使用できないようにする。
- 同一バージョンを重複登録しない。
- リリース済み成果物を変更しない。
- 使用済みRefresh Tokenを再利用できないようにする。

複数のレコードを更新する処理では、D1のトランザクションを利用し、招待コードの二重使用や端末上限の競合を防止する。

## 13. APIセキュリティ

- HTTPSを必須とする。
- API入力値を検証する。
- レート制限を設ける。
- Access Tokenの有効期限を15分とする。
- Refresh Tokenの有効期限を30日とする。
- Refresh Tokenをハッシュ化して保存する。
- 秘密情報をログに出力しない。
- 端末の所有関係を検証する。
- ゲームチケット署名鍵をManifest署名鍵から分離する。
- 管理者操作を監査ログに記録する。

## 14. 運用方針

初期実装では管理画面を作成せず、管理者による手動操作を基本とする。

Cloudflareの利用量・料金を月1回確認する。

D1のバックアップ・エクスポート手順を整備する。

Cloudflare Freeプランを初期構成の基準とするが、利用量上限や機能制限を定期的に確認する。

## 15. 実装前の確認事項

- [ ] 全APIのOpenAPI定義
- [ ] 共通レスポンス形式
- [ ] D1のCREATE TABLE定義
- [ ] 外部キー・一意制約
- [ ] 招待コードの生成・ハッシュ方式
- [ ] Refresh Tokenのローテーション処理
- [ ] 端末登録競合対策
- [ ] ゲームチケットJWS仕様
- [ ] 失効情報の署名形式
- [ ] R2の期限付きアクセス方式
- [ ] Cloudflare利用量・料金確認
- [ ] D1バックアップ手順

以上を満たした後、API実装に着手する。

### 12.1 必須制約・インデックス

実装時のD1スキーマでは、少なくとも以下を定義する。

- `debuggers.id`：PRIMARY KEY。
- `invites.id`：PRIMARY KEY、`invites.code_hash`：UNIQUE、利用済み・失効状態を条件付き更新で一度だけ遷移させる。
- `devices.id`：PRIMARY KEY、`devices.debugger_id`：FOREIGN KEY、`devices.status`と`debugger_id`の複合検索用INDEX。
- `devices.public_key`：UNIQUE（同一公開鍵の複数端末登録を拒否）。
- `refresh_tokens.id`：PRIMARY KEY、`token_hash`：UNIQUE、`device_id`と`family_id`にINDEXおよびFOREIGN KEY。
- `auth_nonces.id`：PRIMARY KEY、`nonce_hash`：UNIQUE、`device_id`にFOREIGN KEY、`expires_at`にINDEX。
- `releases.id`：PRIMARY KEY、`version`：UNIQUE。
- `release_channels.channel`：UNIQUE、`release_id`：FOREIGN KEY。
- `audit_logs.id`：PRIMARY KEY、`created_at`にINDEX。

外部キー制約はD1接続で有効化し、招待消費・端末登録・Refresh Tokenローテーションはトランザクションまたは条件付きUPDATEで競合を防ぐ。端末上限2台は同時登録競合を含めてトランザクション内で検査する。
