# Air Hockey Skill Battle

キーボードまたはコントローラーで遊べる、スキル付きエアホッケーゲームです。CPU対戦、ローカル2人対戦、オンライン対戦に対応しています。

## 共同作業・開発ルール（設計書の準拠）

共同作業で機能追加・修正・リファクタリングを行う際は、`docs/design/` 配下の設計書に準拠してください。

- [ディレクトリ構成](docs/design/directory-structure.md) / [移行計画](docs/design/migration-plan.md)：モジュール分割方針と移行計画
- [ゲームロジック](docs/design/game-logic.md)：スキル・物理・勝敗判定の仕様
- [システム構成](docs/design/system-architecture.md) / [サーバー構成](docs/design/server-architecture.md)：クライアント・サーバー間の構成と責務境界
- [通信プロトコル仕様](docs/design/protocol-specification.md)：MessagePack 電文仕様・互換性ルール
- [テスト戦略](docs/design/test-strategy.md)：単体・結合テストの観点と基準

仕様や構成を変更した場合は、該当する設計書・テストもあわせて更新し、マージ前に全テストが通ることを確認してください。

### 開発者向け

テストを実行するには（仮想環境有効化後）：

```powershell
python -m unittest discover -s test
```

## 動作環境

- Windows
- Python 3
- インターネット対戦では、ホスト側で UDP 通信ができるネットワーク環境

## セットアップ

### 1. Python をインストールする

Python 3.11 以上がインストールされていない場合は、[Python の公式サイト](https://www.python.org/downloads/)からインストールしてください。インストール後、PowerShell を開いて次のコマンドを実行し、Python が使えることを確認します。

```powershell
py --version
```

`py` コマンドが使えない場合は、代わりに `python --version` を実行してください。以降の手順でも、`py` が使えない場合は `py` を `python` に置き換えます。

### 2. プロジェクトのフォルダーを開く

PowerShell で、この README があるプロジェクトのフォルダーへ移動します。たとえば、ダウンロードフォルダーにある場合は次のようにします。

```powershell
cd "$HOME\Downloads\smash_demo"
```

### 3. 仮想環境を作成して有効化する

仮想環境を作成します。

```powershell
py -m venv .venv
```

続けて有効化します。

```powershell
.\.venv\Scripts\Activate.ps1
```

成功すると、PowerShell の入力行の先頭に `(.venv)` と表示されます。スクリプトの実行が許可されていないというエラーが出た場合は、この PowerShell ウィンドウだけ一時的に許可してから、もう一度有効化してください。

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 4. 必要なライブラリをインストールする

プロジェクトは `pyproject.toml` を使用して依存関係を管理しています。開発環境をセットアップするには、仮想環境を有効にして次を実行します。

```powershell
python -m pip install --upgrade pip
python -m pip install -e ".[client]"
```

これにより、ゲームクライアントを実行するのに必要なすべてのライブラリ（pygame, msgpack）がインストールされます。

サーバーだけを実行する環境では、次のようにしてサーバー用依存関係をインストールします。

```powershell
python -m pip install -e .
```

### 5. ゲームを起動する

```powershell
python main.py
```

ゲームを終了するには、ウィンドウを閉じてください。次回以降は、PowerShell でプロジェクトフォルダーへ移動して仮想環境を有効化してから起動してください。

### 開発者向け

変更時の責務分担、ゲームルール・通信の扱い、テストとドキュメント更新の方針は [開発ポリシー](docs/development-policy.md) を参照してください。

このプロジェクトはモジュール化された構造を持ち、以下のディレクトリレイアウトとなっています：

```
smash_demo/
├── src/smash_demo/       # ソースコード（クライアント・サーバー・共有）
├── tests/               # テストファイル（unit/integration/load/server）
├── docs/                # 設計文書
├── main.py              # クライアント起動スクリプト
├── server.py            # サーバー起動スクリプト
└── pyproject.toml       # 依存関係定義
```

テストを実行するには：

```powershell
python -m unittest discover tests/
```

## ゲームモードと操作

Booomのメインで爆弾を付けたボールは、相手だけでなく使用者本人が打ち返した場合も爆発します。爆発の効果は相手側に適用されます。

試作キャラクター **Domain** は、メインで6秒間、自機を中心に円形の領域を広げ、1秒で自陣と中央のデッドゾーンを満たします。領域はフィールドと相手の移動エリアを越えません。領域展開中はオーラでボールを弾けず、核で打ち返します。領域内にボールがある間はSPが毎秒5増え、STが毎秒1.5減ります（ダブルスではST消費に補正がかかります）。領域内で発動したスマッシュは威力が上がり、相手に命中すると2秒間移動が遅くなり、城に命中すると3秒間毎秒2ダメージを与えます。サブはHPの空き分に最大12のシールドを3秒間付与します。数値は仮設定です。

Domainを選択肢から外す場合は `src/smash_demo/shared/rules/characters.py` の `ENABLE_EXPERIMENTAL_DOMAIN` を `False` にして、ゲームやサーバーを再起動します。オンラインでDomainを使う場合は、サーバーと全参加者・観戦者を対応版に更新してください。

Domainの使用者がBreakすると、領域はその場で解除されます。すでに発動した特殊スマッシュは残ります。

スマッシュ中のボールは紫色に輝き、周囲をエネルギーの帯が巡ります。スマッシュのカードも紫色で、SPが溜まると光が巡ります。ゲージはストックを持っている間は薄く点灯し、その上に次のストックの溜まり具合が表示されます。ストックが上限に達すると満タンで表示されます。ボールをこすると滑りの強さに応じた火花が散り、スピン中は回転方向と強さに応じた光が表示されます。プレイヤーへの着弾時はスタミナ減少に応じた衝撃が表示され、城への命中時はダメージ量に応じて光の色や広がりが変わります。回復やシールド、一部の強化中は対応するゲージにも光が表示されます。

選択画面では上下キーまたは左スティックで項目を選び、`Enter` / `Space` またはコントローラーの下ボタンで決定します。コントローラーの右ボタンでは、準備手順の一つ前の段階に戻ります。再戦画面からスキル編成を開いた場合も、スキル編成からは元の準備手順へ戻ります。Options メニューの「ホームに戻る」は最初のモード選択に戻ります。オンラインのルームや試合から戻る場合は接続を終了します。

最初に固定スキル、カード、ダブルスから選び、次に対人戦かCPU戦を選びます。オンライン対戦は固定スキルモードで選択できます。CPU戦はレベル1〜4を選択でき、固定スキルとダブルスではおすすめ構成またはCPUカスタムでスキルを指定できます。カスタムでは上下で枠を選び、左右で変更し、重複しない3種類を選んで決定します。ダブルスでは全CPUに同じ構成を適用します。

固定スキルの **Haste** は、サブスキルで4秒間 MAG を18上げ、効果中に発動したスマッシュの威力を高めます。メインスキルは最初の発動で裂け目を作り、3秒後にもう一度押すと裂け目へ戻って相手の城方向へ斬撃を飛ばします。斬撃に当たったボールは、それまでの進行方向に関係なく、命中位置に応じて敵城側へ飛びます。中央では真横、上下の端ではそれぞれ最大15度の角度になります。斬撃は中心に近いほど強く、発生直後の0.015秒間が最大威力で、その後は消える直前にかけて強化分が40％まで下がります。中央に最大威力で命中するとボールの縁が黄色くなります。命中後はボールが進むにつれて強化が消え、プレイヤーのオーラや城に触れると強化が解除されます。上下の壁で反射しても解除されず、城に当たる場合は強化されたダメージを与えてから解除されます。2回目の発動後のクールダウンは8秒です。

試合後は再戦、スキル変更後の再戦、対戦設定またはホームへの移動を選べます。カードモードでは固定スキルの編成がないため、対戦設定に戻ります。試合中の Options ボタンではポーズメニューから対戦設定またはホームに戻れます。

試合中のキーボード操作は次のとおりです。

| プレイヤー | 移動 | スキル |
| --- | --- | --- |
| 1P | `W` `A` `S` `D` または左クリック長押しでカーソル方向へ移動 | `1` `2` `3` `4` |
| 2P | `I` `J` `K` `L` | `7` `8` `9` `0` |

左クリックでプレイヤーを動かすときは、プレイヤーの中心からカーソルまでの距離に応じて速度が変わります。カーソルを遠くに置くほど速く、近づけるほど細かく移動します。最大速度はコントローラーのスティック最大入力の2倍で、Speedスキル中はさらに2倍になります。ゲームコントローラーにも対応しています。

ボールの中心が自分側の移動可能エリアに連続6秒とどまると、HP上限が20侵食されます。1.8秒前からカウントダウンが表示されます。その後も同じエリアにある間は毎秒8ずつ上限が減り、侵食部分は試合中は回復できません。エリアから出ると保持時間はリセットされます。ダブルスではチーム共通のHP上限に適用されます。

## オンライン対戦

Hasteをオンラインで使う場合は、サーバーと参加者全員の `main.py` / `server.py` を同じバージョンに更新してください。

オンライン対戦では、1台の PC をサーバーにして、各プレイヤーがそれぞれの PC から接続します。ルームを作成すると6文字のルームコードが発行され、参加者はそのコードを入力します。1ルームの参加上限は8人です。ロビーでは全員が観戦ロールで参加し、ルーム作成者が各参加者のロールを「観戦 → 1P → 2P」の順に切り替えます。1Pと2Pを1人ずつ設定してスキル選択へ進み、両者が決定すると試合が始まります。試合後もロールは維持され、次の試合前に変更できます。異なるルームコードの対戦は互いに影響しません。**サーバーを先に起動し、その後、プレイヤーがゲームを起動してください。** サーバーと各ゲーム用に、それぞれ PowerShell のウィンドウを使います。各ウィンドウで、セットアップ時に作成した仮想環境を有効にしてください。

試合中は自分の操作をローカルで予測し、相手とボールはサーバー状態を補間表示します。補間バッファは初期値1tick（約17ms）で、RTT変動とスナップショット到着間隔の揺れに応じて1〜4tick（約17〜67ms）の範囲で徐々に調整します。

試合画面にはRTT、揺らぎ（JIT）、現在の補間バッファ（BUF）を表示します。クライアントは1秒ごとにサーバーへUDP pingを送り、RTTは往復時間の平滑値です。JITはRTT測定値の変動とスナップショット到着間隔の揺れを元に算出します。時計の同期は必要ありません。測定値にはアプリケーション側の送受信処理時間も含まれ、通信経路だけの遅延とは一致しません。

オンライン試合中は、FPSとフレーム時間（FT）の平均、直近2秒間の95パーセンタイル（P95）と最大値（MAX）も表示します。値は0.5秒ごとに更新され、描画の一時的な引っ掛かりを見つける目安になります。

### 1. サーバーを常時実行する方法

サーバーを常時実行するには、以下のいずれかの方法をおすすめします。

#### Windows サービスとして実行する（推奨）

PowerShell を管理者として実行し、以下の手順でサービスを作成します。

**1. 必要なモジュールをインストール**

```powershell
Install-Module -Name ServiceControl -Force
```

**2. サービス定義ファイルを作成**

`C:\Program Files\smash_server\` にフォルダーを作成し、`server.ps1` を配置します。

```powershell
New-Item -ItemType Directory -Path "C:\Program Files\smash_server"
```

`C:\Program Files\smash_server\server.ps1` に以下を記述：

```powershell
# サーバー実行スクリプト
$projectPath = "C:\Users\show5\smash_demo"
Set-Location $projectPath

# 仮想環境を有効化
. .\.venv\Scripts\Activate.ps1

# サーバーを起動
python server.py --host 0.0.0.0 --port 8765 --stats --stats-interval 60
```

**3. サービスを作成**

```powershell
New-Service -Name "SmashServer" `
  -BinaryPathName "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -File `"C:\Program Files\smash_server\server.ps1`"" `
  -DisplayName "Smash Game Server" `
  -Description "Air Hockey Skill Battle Server" `
  -StartupType Automatic
```

**4. サービスを開始**

```powershell
Start-Service SmashServer
```

**5. サービスの確認と管理**

```powershell
# 状態確認
Get-Service SmashServer

# 手動停止
Stop-Service SmashServer

# 自動開始設定を解除
Set-Service SmashServer -StartupType Disabled

# サービス削除
Remove-Service SmashServer
```

#### WinSW を使用する方法（より柔軟）

[WinSW](https://github.com/winsw/winsw) を使うと、より詳細な設定が可能です。

**1. WinSW をダウンロード**

`C:\Program Files\smash_server\winsw.exe` に配置します。

**2. 設定ファイルを作成**

`C:\Program Files\smash_server\winsw.xml`：

```xml
<service>
  <id>smash-server</id>
  <name>Smash Game Server</name>
  <description>Air Hockey Skill Battle Server</description>
  <executable>python</executable>
  <arguments>-m venv .venv 2>$null; .\.venv\Scripts\Activate.ps1; python server.py --host 0.0.0.0 --port 8765 --stats</arguments>
  <log mode="roll"></log>
  <onfailure action="restart" delay="10 sec"/>
  <log_on_as>
    <domain>NT AUTHORITY</domain>
    <account>NETWORK SERVICE</account>
    <password></password>
  </log_on_as>
</service>
```

**3. サービスをインストール**

```powershell
cd "C:\Program Files\smash_server"
.\winsw.exe install
.\winsw.exe start
```

#### その他の方法

- **タスクスケジューラー**: ログオン時に自動起動するように設定可能
- **nssm (Non-Sucking Service Manager)**: よりシンプルなサービス化ツール

### 2. プレイヤーがサーバーに接続する

各プレイヤーの PC でプロジェクトフォルダーへ移動し、仮想環境を有効にしてから、ホスト PC の IP アドレスを指定してゲームを起動します。

```powershell
python main.py --online --server 192.168.1.10:8765
```

`192.168.1.10` は例です。実際にはホスト PC の IP アドレスに置き換えてください。同じ PC 上で動作確認する場合は、`127.0.0.1:8765` を指定します。タイトル画面でオンライン対戦を選び、ルーム作成側は「ルームを作成」、参加側は「ルームコードで参加」を選んでください。参加側は作成側に表示されたコードを入力します。全員がロビーに入った後、ルーム作成者が一覧で `Enter` または `A` を押してロールを切り替えます。1Pと2Pを1人ずつ設定し、`Space` でスキル選択へ進みます。選ばれた2人は各自キャラクターを3体選び、両者が決定すると試合が始まります。それ以外の参加者は待機中・試合中とも観戦できます。試合終了後もロールは維持され、必要に応じて次の試合前に変更できます。

サーバーは既定で UDP ポート `8765` を使用します。同じネットワーク内から接続する場合も、ホスト PC のファイアウォールでこのポートへの UDP 通信を許可してください。インターネット越しに自宅の PC をホストにする場合は、ルーターで UDP ポート `8765` をホスト PC に転送し、接続するプレイヤーにホストのグローバル IP アドレスを伝える必要があります。

オンライン対戦には自動マッチメイキング、アカウント管理、通信の暗号化はありません。ルームコードと接続先の IP アドレスは、信頼できる相手とのみ共有してください。ルーム作成・参加機能を使うには、両方のゲームとサーバーで更新後のプログラムを使用してください。

## よくある問題

- **`No module named 'pygame'` と表示される**: 仮想環境を有効にし、`python -m pip install pygame` を実行してください。
- **`py` が見つからない**: Python がインストールされていることを確認し、`py` の代わりに `python` を使ってください。
- **オンラインで相手と接続できない**: サーバーが起動しているか、接続先 IP アドレスとポート番号が正しいか、ホスト側のファイアウォールで UDP `8765` が許可されているかを確認してください。
