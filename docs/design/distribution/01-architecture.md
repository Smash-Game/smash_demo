# Smash 配布システム アーキテクチャ設計

## 1. 目的

SmashのWindows向けデバッグ版を、招待制で安全に配布・更新できる仕組みを構築する。

利用者はLauncherのみを使用し、ゲーム本体の取得、認証、更新、起動、ロールバックを実行できるものとする。

GitHubリポジトリへのアクセス権限を配布先の利用者に付与する必要はない。

## 2. 基本方針

- 招待制による利用者管理を行う。
- Launcherを通じて認証・更新・起動を行う。
- ゲーム本体とLauncherを分離する。
- ゲーム通信はGameServerと直接行う。
- VPNソフトウェアの導入を必須にしない。
- 通信には標準化された暗号化方式を採用する。
- 配布ファイルの完全性と真正性を検証する。
- 未認証の接続を本番環境で許可しない。
- 初期運用では追加コストを極力抑える。

## 3. システム構成

| 構成要素 | 採用技術 | 役割 |
|---|---|---|
| 認証・配布API | Cloudflare Workers | 認証、端末管理、配布制御 |
| データベース | Cloudflare D1 | 利用者、招待、端末、リリース情報 |
| ファイル配布 | Cloudflare R2 | Launcher・ゲーム本体の配布 |
| クライアント | Windows Launcher | 認証、更新、起動 |
| ゲームサーバー | Sakura VPS | ゲームセッション・対戦処理 |
| CI/CD | GitHub Actions | ビルド、署名、アップロード、リリース |

## 4. 各構成要素の責務

### 4.1 Cloudflare Workers

以下を担当する。

- 招待コードの検証
- 利用者認証
- Access Token・Refresh Tokenの発行
- 端末登録・失効
- リリース情報の提供
- ダウンロード用トークンの発行
- ゲーム接続チケットの発行

Workersはゲームプレイ中のUDP・QUIC通信を中継しない。

### 4.2 Cloudflare D1

以下の情報を管理する。

- 利用者情報
- 招待コード情報
- 端末情報
- Refresh Token情報
- リリース情報
- リリースチャンネル
- 監査ログ

Refresh Tokenなどの秘密情報は、平文ではなくハッシュ化して保存する。

### 4.3 Cloudflare R2

以下の配布ファイルを保存する。

- ゲーム本体
- Launcher関連ファイル
- Manifest
- Manifest署名ファイル

配布ファイルは原則として非公開とし、認証済み利用者に対して期限付きアクセスを提供する。

### 4.4 Windows Launcher

以下を担当する。

1. 利用者認証
2. 端末認証
3. リリース情報取得
4. Manifest署名検証
5. SHA-256によるファイル検証
6. ゲーム本体のダウンロード
7. ゲーム本体の起動
8. 起動状態の確認
9. 起動失敗時のロールバック

Launcherとゲーム本体は独立したアプリケーションとして管理する。

### 4.5 Sakura VPS GameServer

以下を担当する。

- ゲーム接続受付
- ゲームチケット検証
- セッション管理
- ルーム管理
- ゲーム状態の管理
- リアルタイム通信

Workersをゲーム通信の中継として使用しない。

認証が完了するまでゲームセッションやルームを生成しない。

### 4.6 GitHub Actions

以下を自動化する。

1. ゲーム本体のビルド
2. 配布パッケージ作成
3. SHA-256計算
4. Manifest生成
5. Manifest署名
6. R2へのアップロード
7. D1へのリリース登録
8. リリースチャンネル更新

## 5. ゲーム通信方式

### 5.1 採用方針

ゲーム通信には以下の標準仕様を採用候補とする。

- QUIC v1（RFC 9000）
- TLS 1.3 over QUIC（RFC 9001）
- QUIC DATAGRAM（RFC 9221）

VPNを使用せず、LauncherからGameServerへ直接接続する。

### 5.2 通信の使い分け

| 通信方式 | 用途 |
|---|---|
| HTTPS | Launcher認証・配布API |
| QUIC Stream | ゲーム接続認証・制御 |
| QUIC DATAGRAM | リアルタイム入力・Snapshot |

QUIC DATAGRAMは再送を保証しないため、リアルタイム性が重要なゲームデータに使用する。

認証や接続制御など、確実な到達が必要な処理はQUIC Streamを使用する。

### 5.3 実装ライブラリ

Python側は `aioquic` を第一候補とする。

Unity導入前の先行検証では、Windows 11 Home build 26300の開発環境を基準に、Windows x64の.NET 10 LTSコンソールアプリからMicrosoft公式MsQuic C# Bindingsを利用する方針とする。初期PoCのTLS providerはSchannelを第一候補とし、TLS 1.3ハンドシェイクの実測をもって確認する。`System.Net.Quic` の公開 `QuicConnection` APIはStreamの送受信を提供する一方、QUIC DATAGRAMの送受信APIを公開していないため、Smashの必須要件を満たす完全な参照クライアントには使用しない。必要であればTLS/Streamのみの診断用ハーネスとして利用できるが、DATAGRAM相互接続の合格判定には使用しない。

.NET 10は2026年12月時点でサポート中のLTSであり、SDK/runtimeは最新パッチを維持する。

Unity/C#側は以下を比較・検証する。

- MsQuic Native APIを利用した実装
- QUIC DATAGRAMに対応する保守可能なライブラリ

Unity/C#側の実装ライブラリは現時点で未確定とする。

最初にPython `aioquic` と.NET 10 + MsQuic C# Bindingsのコンソールハーネス間でQUIC v1、TLS 1.3、Stream、DATAGRAMの基礎通信を検証し、その後Unity導入時に同じバインディングをUnityへ統合できるか検証する。Unity/C#側の採用判断は、Unity EditorとWindows Standalone PlayerでQUIC v1、TLS 1.3、Stream、DATAGRAMおよび証明書検証を確認した後に行う。

Unity導入前の先行検証用として、`experiments/quic-poc/client-dotnet/` にWindows x64・.NET 10コンソールハーネスを配置する。Microsoft公式MsQuic C# Bindingsはソースプロジェクトとして提供されるため、PoCでは `microsoft/msquic` の `v2.6.4` タグから必要なC#ライブラリソースをMITライセンス・出典情報付きで隔離して配置し、.NET Standard 2.1をターゲットとする。ネイティブWindowsランタイムは `Microsoft.Native.Quic.MsQuic.Schannel` NuGetパッケージ `2.6.4` を使用する。最初の実行ゲートはMsQuic APIのロード・初期化のみとし、成功後に接続、証明書検証、Stream、DATAGRAMの順に実装・検証する。現時点ではソースとプロジェクトの追加までで、ローカルビルド・実行結果は未確認である。

PoCで要件を満たせない場合は、通信方式を再検討する。

DATAGRAMを単純にStreamへ置き換えることは禁止し、設計レビューを必要とする。

## 6. 認証構成

### 6.1 Launcher認証

LauncherはWorkersのHTTPS APIを通じて認証する。

- Access Token：15分
- Refresh Token：30日
- Refresh Token：端末に紐付ける
- Refresh Token：更新時にローテーションする
- Refresh Token保存：Windows DPAPIを使用する

### 6.2 端末管理

端末ごとにEd25519鍵ペアを生成し、秘密鍵はWindows DPAPIで保護する。公開鍵をWorkersへ登録し、Refreshなど端末認証を伴う要求では端末秘密鍵によるProof of Possession署名を必須とする。`device_id`は識別子であり認証証明ではない。

1利用者につき有効端末は最大2台とする。

3台目の登録要求は拒否する。

既存端末の自動失効は行わず、利用者または管理者が明示的に失効させる。

### 6.3 ゲーム接続認証

Workersが発行するゲーム接続チケットを使用する。

- 署名方式：Ed25519
- 有効期限：60秒
- 使用回数：1回
- 識別子：jti
- Manifest署名鍵とは別の鍵を使用する

ゲームチケットはQUIC Stream上で送信する。

QUIC接続時は、最初にTLS 1.3ハンドシェイクとサーバー証明書検証を完了し、その後QUIC Stream上でゲームチケットを提示する。GameServerはアプリケーション認証（署名、有効期限、接続先、端末情報、jti再利用、失効状態）を完了するまでセッション・ルーム・プレイヤー枠を確保しない。

## 7. 失効情報の同期

GameServerは署名付き失効情報を60秒間隔で取得する。

取得した情報はローカルにキャッシュする。

ゲームパケットごとにWorkersやD1へ問い合わせない。

失効情報を5分間更新できない場合、新規認証を拒否する。

既存接続についても失効情報の更新時に再評価し、失効端末の接続を切断する。

## 8. 配布ファイルの安全性

### 8.1 Manifest

Manifestには以下の情報を含める。

- バージョン
- ファイル名
- ダウンロード先
- ファイルサイズ
- SHA-256
- リリース日時
- 署名鍵ID

### 8.2 署名方式

- 署名方式：Ed25519
- JSON正規化：RFC 8785 JCS
- 文字コード：UTF-8
- BOM：なし
- 署名形式：Detached Signature

署名対象はManifestのRFC 8785 JCS正規化後のUTF-8バイト列とする。`key_id`（`kid`）は正規化対象Manifest内に含め、署名対象に含める。Detached SignatureファイルはBase64URL no-paddingのASCII表現とし、署名対象バイト列の再構成規則を固定する。LauncherはManifest署名を検証した後、ダウンロードしたファイルのSHA-256を検証する。

署名検証またはハッシュ検証に失敗した場合、ゲーム本体を起動しない。

### 8.3 鍵管理

Manifest署名鍵とゲームチケット署名鍵を分離する。

秘密鍵はGitHub Actions SecretsまたはCloudflare Workers Secretsで管理する。

秘密鍵をLauncherやゲーム本体に含めない。Launcherには初期Trust Root公開鍵を内蔵し、更新鍵情報はTrust Rootまたは現在信頼済み鍵による署名を検証してから追加する。

## 9. 更新・ロールバック

Launcherはゲーム本体をバージョン別に管理する。

保持するバージョンは以下の3世代とする。

- 現在のバージョン
- 直前のバージョン
- その1つ前のバージョン

起動状態は `PROCESS_STARTED` → `WINDOW_READY` → `AUTHENTICATED` → `CONNECTED` → `IN_GAME` に分離する。`WINDOW_READY`はウィンドウ初期化完了のみを示し、ゲーム接続成功を意味しない。Launcherは起動後30秒以内に`WINDOW_READY`を受信できた場合に起動初期化成功と判定する。`WINDOW_READY`前のプロセス終了・タイムアウトのみ自動ロールバック対象とする。`WINDOW_READY`後の認証・接続・ゲームプレイ失敗は自動ロールバックせず、個別のエラーとして記録する。

`WINDOW_READY`受信後の認証・接続・ゲームプレイ中の不具合は自動ロールバックの対象外とする。

Launcher自身の自動更新は初期実装の対象外とする。

## 10. CI/CD・リリース

初期リリースチャンネルは `debug` のみとする。

タグ形式：

`debug-vX.Y.Z`

リリース処理は以下の順序で実施する。

1. ビルド
2. ハッシュ計算
3. Manifest生成
4. Manifest署名
5. R2アップロード
6. D1登録
7. チャンネル更新

リリース状態は`building` → `staged` → `published`（失敗時は`failed`）とする。途中で失敗した場合、`published`への遷移およびチャンネル参照更新を行わない。

リリース済み成果物の上書きは禁止する。

## 11. セキュリティ要件

- HTTPSを必須とする。
- TLS証明書の検証を必須とする。
- QUICのTLS 1.3による通信保護を使用する。
- 独自暗号方式を実装しない。
- 認証前にゲームリソースを確保しない。
- ゲームチケットを平文UDPで送信しない。
- 秘密鍵をクライアントに含めない。
- トークンや秘密情報をログに出力しない。
- 未認証のUDP MessagePack v2.0を本番環境で受け付けない。

## 12. 運用方針

- 初期段階では管理画面を作成しない。
- 管理者による手動操作を基本とする。
- Cloudflareの利用量・料金を月1回確認する。
- D1のバックアップ・エクスポート手順を整備する。
- 監査ログは180日保存する。
- Launcherローカルログは30日保存する。

## 13. 検証項目

本実装前に以下を検証する。

- PythonとUnity/C#間のQUIC相互接続
- TLS 1.3による暗号化
- 証明書検証
- QUIC Stream通信
- QUIC DATAGRAM通信
- パケットロス・遅延時の動作
- チケット期限切れ・改ざん・再利用
- 端末失効
- Launcherの起動確認
- 更新失敗時のロールバック
- 2・4・6・8ルームでの負荷試験

## 14. 未確定事項

以下は検証完了まで確定扱いしない。

- Unity/C#側のQUIC実装ライブラリ
- UnityとネイティブQUICライブラリの統合方法
- Windows向けネイティブライブラリの配布方式
- QUIC DATAGRAMの具体的なペイロード設計
- 再接続時のセッション復旧方式
- 実環境での負荷・通信品質

これらはPoCと設計レビューを経て確定する。

## 15. 接続認証とLauncher-Game間連携の確定事項

- Launcherはゲーム接続直前にWorkersから60秒TTLのGame Ticketを取得する。
- Ticketはコマンドライン引数・環境変数・ログへ渡さず、ACLを限定したランダム名Named PipeでGameプロセスへ受け渡す。
- Named Pipeは現在のユーザーSIDに限定したACLを設定し、Launcherは接続元プロセスIDが起動したGameプロセスと一致することを確認する。
- GameServerはQUIC TLS 1.3のサーバー認証完了後、QUIC StreamでTicketを検証する。
- Ticket検証前にセッション・ルーム・プレイヤー枠を作成しない。
- Python `aioquic` とUnity/C#実装のQUIC DATAGRAM相互接続PoCを完了するまで、Unity/C#ライブラリ選定と本番統合へ進まない。
