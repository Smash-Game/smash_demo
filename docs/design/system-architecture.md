# Smash Demo システム全体構成

## 1. 目的

本資料は、Python/pygame版の実装を、将来のUnity/C#移行を妨げない責務分離構成へ移行するための全体設計を定義する。

最重要要件は以下である。

- サーバー権威型を維持する。
- クライアントの座標・HP・ダメージを確定状態として採用しない。
- pygameをサーバー側から排除する。
- ゲームルールと描画を分離する。
- 現行の固定スキル、カード、ダブルス、ルーム、対戦挙動を段階的に移行する。

## 2. 現行構成と移行後構成

現行の主要な依存は次のとおりである。

```text
main.py
  ├─ pygame：ウィンドウ、入力、描画、画像、コントローラー
  ├─ Player / Ball / Physics / Skills：ゲームロジック
  ├─ メニュー、ローカル対戦、CPU、ダブルス、オンライン画面
  └─ online_net.py：UDP通信

server.py
  ├─ pygame：キー定数とサーバー起動時の直接参照
  ├─ main.Player / main.Ball：ゲームロジック
  └─ UDP、ルーム、入力、試合、Snapshot配信

test_haste.py
  ├─ main.Player / main.Ball
  └─ server.pyのSnapshot変換関数
```

移行後は次の方向とする。

```text
Client Presentation
  └─ Client Application
       ├─ Input Adapter
       ├─ Network Adapter
       └─ Client Simulation/Prediction
            └─ Shared Protocol / Snapshot Models

Server Transport
  └─ Server Application
       ├─ ConnectionManager
       ├─ RoomManager
       ├─ MatchManager
       └─ Match Simulation
            ├─ Shared Rule Definitions
            ├─ Player / Ball
            ├─ Physics / Collision
            └─ Skills / GameRules
```

依存方向は、プレゼンテーションがアプリケーションと共有モデルに依存し、サーバーが共有シミュレーションに依存する方向とする。共有シミュレーションはpygame、socket、Unity APIに依存しない。

## 3. レイヤー責務

### 3.1 Shared

- キャラクター定義、ルール定数、ゲーム状態型、入力型を保持する。
- サーバーとクライアントで共通の検証条件を提供する。
- Python固有の型や実装をUnity移植仕様に混在させない。

### 3.2 Server

- 接続とセッションを管理する。
- ルーム、役割、チーム選択、試合フェーズを管理する。
- クライアント入力を検証し、サーバーのみが最終状態を更新する。
- 60Hzの固定tickで試合を進行し、状態とackを含むSnapshotを配信する。

### 3.3 Client

- キーボード、コントローラー、マウスを共通入力へ変換する。
- プロトコルを送受信し、ローカルプレイヤーを予測する。
- サーバーSnapshotを補間し、表示状態を更新する。
- pygame画像、フォント、画面、アニメーション、サウンドを描画層に限定する。

## 4. データフロー

### 4.1 サーバー権威フロー

```text
Client input
  -> Input adapter
  -> Network message
  -> Connection/session validation
  -> InputValidator
  -> Server match queue
  -> Player update
  -> Ball/Physics update
  -> Win/damage rules
  -> Snapshot
  -> UDP delivery
  -> Client apply/interpolate
```

クライアントは、サーバーから受領した状態をローカル予測の基準に使う。サーバーSnapshotが到着したときに、ローカル予測との差分を再調整する。

### 4.2 ロビー・試合フェーズ

現行フェーズを概念的に維持する。

```text
LOBBY
  -> TEAM_SELECT
  -> PLAYING
  -> FINISHED
  -> LOBBY
```

- `LOBBY`：ルーム参加者、オーナー、役割割当を管理する。
- `TEAM_SELECT`：1P、2Pの固定スキルチームを選択する。
- `PLAYING`：サーバーが物理、スキル、ダメージ、勝敗を更新する。
- `FINISHED`：現在の試合結果を配信し、終了遅延後にロビーへ戻る。

現行の終了後約3秒のロビー復帰と、試合結果後のロール維持は移行時に維持する。

## 5. サーバー権威境界

サーバーが最終決定する項目は以下である。

- プレイヤーとボールの座標・速度
- HP、シールド、スタミナ、SP
- スキル発動可否と残り時間
- ボール衝突、反射、スピン、スマッシュ
- 城へのダメージ
- 勝敗
- 試合tickとフェーズ

クライアントが送れる情報は、移動意図とスキルedgeに限定する。座標、HP、ダメージ、勝敗、スキル発動済み状態を確定パケットとしてサーバーへ送らない。

## 6. Unity移行境界

移行対象は言語非依存の仕様と状態遷移であり、Pythonのクラス階層ではない。

- PythonとC#が同じフィールド名、型、列挙、単位、tickを共有する。
- 物理量の単位は、座標をpx相当のゲーム単位、速度をゲーム単位/秒、時刻を秒またはtickとして明確化する。
- Python固有の辞書、set、配列順序、float型の暗黙変換は移行対象の仕様に含めない。
- Unity側は描画と入力、サーバーから受け取った状態の再構築を担当する。

## 7. セキュリティと運用境界

- 現行は暗号化・アカウント認証を持たない。これは維持できる現行機能ではなく、本番移行前に別途決定が必要な未確定事項である。
- セッション、ルーム、役割、チーム選択はサーバーで検証する。
- エンドポイントベースの認識だけで接続を許可せず、セッションIDと参加者の紐付けを導入する。
- 不正パケット、切断、タイムアウト、レート制限を監視可能にする。
