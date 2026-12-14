# Smash Demo ゲームロジック設計

## 1. 設計原則

ゲームロジックはpygame、socket、画像、キー、Unity APIに依存しない。座標・速度・時刻・ダメージ・状態遷移は言語非依存の数値と列挙で表現する。

本資料は現行挙動を維持する設計であり、数値・優先順位・処理順を推測して変更しない。

## 2. 主要モジュール

```text
CharacterDefinition
  -> SkillDefinition

Player
  -> Status / Cooldowns / Timers / SkillState

Ball
  -> PhysicsState / HasteState / SmashState

Physics
  -> Collision

MatchState
  -> GameRules
  -> MatchSimulation
```

### 現行コードへの対応

上の図は責務の概念図であり、同名のクラスがすべて実装済みという意味ではない。現在の主な配置は次のとおり。

| 責務 | 現在の配置 | 現状 |
|---|---|---|
| ルール定義 | `shared/rules/field.py`、`player.py`、`ball.py`、`skills.py`、`modes.py` | フィールド、Player、Ball、スキル、モード固有値を用途別に保持する |
| 互換定数API | `shared/rules/constants.py` | 用途別ルールモジュールから全定数を再公開する。新規内部コードでは所有モジュールを直接参照する |
| キャラクターID・チーム検証 | `shared/rules/characters.py` | キャラクターIDとチーム検証を持つ。クールダウンとカード一覧は互換再公開し、定義元は `skills.py` |
| 幾何設定 | `shared/rules/geometry.py` | シングルス・ダブルスのフィールド形状を保持する |
| Player実体・状態更新 | `shared/simulation/player_sim.py` | Player状態、タイマー、CPU/キー入力からの移動意図、ダメージ・スキル状態を持つ |
| Player制御入力 | `shared/simulation/player_control.py` | CPU、キー、スティック、移動オーバーライドを共通の移動意図へ変換する |
| Player移動適用 | `shared/simulation/player_movement.py` | ノックバック、ダッシュ、速度移動、フィールド境界制限を行う |
| Playerタイマー進行 | `shared/simulation/player_timers.py` | シールド・強化・回復・クールダウン・Booomの時間効果を進める |
| Playerスタミナ・Break | `shared/simulation/player_stamina.py` | スタミナ消費・回復、Break解除、接触時クールダウン・コスト・SP加算を行う |
| Player体力・シールド | `shared/simulation/player_health.py` | HP回復、ダメージ吸収、シールド管理、腐食を適用する |
| Player派生ステータス | `shared/simulation/player_stats.py` | 強化状態とタイマーに基づく攻撃力、魔力、移動速度を算出する |
| Ball状態と物理更新 | `shared/simulation/ball_physics.py` | Ball状態とサブステップ進行を調整し、専用処理を呼び出す |
| Ball tick準備 | `shared/simulation/ball_tick.py` | 経過時間、Booomイベント、Aura状態初期化、Playerの成長由来値を更新する |
| Ball移動計算 | `shared/simulation/ball_motion.py` | 速度正規化、スピン適用、相対速度に応じたサブステップ数を計算する |
| Ballタイマー | `shared/simulation/ball_timers.py` | ポップアップ寿命、Booom爆発表示時間、城ダメージクールダウンを進める |
| Smash状態 | `shared/simulation/ball_smash.py` | Smash所有者・MAG状態の発動と解除、解除時のBall速度復帰を行う |
| フィールド境界応答 | `shared/simulation/ball_boundaries.py` | 上下壁と左右の城側境界で反射し、城ダメージとBall効果解除を行う |
| ゾーン腐食 | `shared/simulation/zone_corrosion.py` | Ballの城側ゾーン滞在時間を進め、Playerの最大HPを腐食させる |
| Player接触応答 | `shared/simulation/collision.py` | BallとPlayerのオーラ・コア接触、反射、ヒット結果を処理する |
| スキル | `shared/simulation/skills.py`、`shared/simulation/abilities/` | 共通の発動条件・クールダウンと、カードおよびキャラクター別の効果処理を分ける。Hasteのブーストと斬撃処理も `abilities/haste.py` に置く |
| 城ダメージ・勝敗判定 | `shared/simulation/damage.py` | ダメージ適用と勝者判定を行う。ポップアップの数値イベントはBall状態に記録する |
| ダメージポップアップ表示 | `client/presentation/hud_renderer.py` | 数値イベントのサイズ・色とHUD描画を扱う |
| CPU行動 | `shared/simulation/cpu_ai.py` | CPUの移動・スキル判断と低スタミナ時のBall回避を行う |
| Snapshot状態モデル | `shared/model/` | Player/Ball同期状態の直列化ヘルパーとMatchStateコンテナを持つ。Player/Ballの実体クラスはsimulation側にある |
| 試合エンティティ生成 | `client/app/match_factory.py` | モード設定からPlayer、Ball、フィールド形状を構成する |
| オンライン試合更新 | `server/match/match_manager.py` | 共有Player/Ballを使い、サーバー入力を適用する |
| ローカル試合更新 | `client/app/local_match.py` | ローカルPlayer/Ballの更新と勝敗状態の反映を行う |
| オンライン試合セッション | `client/app/online_session.py` | オンライン接続の開始・終了、ロビー進行、Snapshot反映を扱う |

キャラクターやスキルの定義を独立したデータモデルとして扱うこと、各Simulationをさらに分けることは今後の整理候補である。

## 3. フィールド・座標仕様

現行の値を初期ルール定数として保持する。

| 項目 | 現行値 | 移行時の扱い |
|---|---:|---|
| 幅 | 1200 | 幅定数 |
| 基本高さ | 720 | 高さ定数 |
| `FIELD_TOP` | 110 | 上境界 |
| 基本 `FIELD_BOTTOM` | HEIGHT - 130 | 下境界 |
| `FIELD_LEFT` | 60 | 左城境界 |
| `FIELD_RIGHT` | 1140 | 右城境界 |
| Player半径 | 26、コア15 | 実値を定数化 |
| Ball半径 | 32 | 実値を定数化 |
| 基本最大HP | 120 | 実値を維持 |
| 基本ATK | 10 | プレイヤーの攻撃力 |
| Ball基礎ダメージ | 20 | 通常速度の成長に応じて増加 |

ダブルスのフィールド拡張、高さ、スケール、レベル成長は現行値を保持する。オンラインでは現行の固定スキル1対1のみを対象とする。ダブルスはローカルモードとして維持し、サーバー対応は別フェーズで検討する。

## 4. CharacterDefinition

現行キャラクターは `Power`、`Rainbless`、`Speed`、`Giant`、`Haste`、`Booom`、`Drinker`。

各定義は以下を持つ。

- character ID
- 表示名はクライアント側リソースとして分離可能
- サブスキルとメインスキル
- クールダウン
- サブスキル使用回数
- スキル固有効果・期間

チームは重複しない3キャラクターとする。現行の固定チームとカードモードを分ける。

## 5. Player

主要データ:

- `player_id`：1または2
- `side`：左側または右側
- `position`：x/y
- `velocity`：vx/vy
- `hp`
- `shields`
- `stamina`
- `break_timer`
- `hit_cooldown_timer`
- `sp`
- `smash_stock`
- `slot_cooldowns`
- `basic_uses`
- `skill_cooldowns`
- `power_timer`
- `speed_timer`
- `giant_timer`
- `heal_timer`
- `Haste`用rift/slash/trail状態
- `Drinker`用アルコール値、酒瓶数、補充時間、千鳥足位相
- キャラクターチーム、スケール、ダブルス情報

主要メソッド:

- `update(dt, move_input)`
- `apply_skill(slot_index)`
- `consume_stamina(amount, ball_contact)`
- `regenerate_stamina(dt)`
- `apply_damage(amount)`
- `absorb_damage(amount)`
- `restore_hp(amount)`
- `add_shield(amount, duration)`
- `is_broken`

キー、コントローラー、画像、CPUランダム設定をPlayerに持たせない。CPUは `CpuController` が共通移動・スキル意図を生成し、Playerはサーバー相当の更新処理を行う。

## 6. Ball

主要データ:

- x/y、vx/vy
- radius、scale、level_growth（プログレスの成長倍率）
- progress、game_level（経過時間と打球量から算出する派生値）
- elapsed
- hit_count
- speed_hit_credit
- smash_owner
- smash_mag_bonus
- last_touch_pid
- curve_rate、spin_elapsed、spin_distance（スピン進行用距離）
- aura_timers、aura_locked、in_aura、rubbing
- castle_damage_cooldowns
- haste_boost、haste_distance

主要メソッド:

- `reset()`
- `activate_smash(owner, mag)`
- `clear_smash()`
- `update(dt, players)`
- `apply_haste_slash(strength, owner)`
- `damage_castle(target, attacker)`

Ballは描画用画像を状態から分離する。ダメージポップアップの数値イベントは同期対象のBall状態として保持し、色・サイズはクライアントのHUDで決める。数値は通常の日本語UIとは別の太字斜体セリフ体（利用可能なフォントがない環境では標準フォント）を使い、文字の形からにじむダメージ量に応じた色の光と上方へ消える光片を添える。表示の終わりは滑らかにフェードする。演出は描画専用で同期状態を変更しない。

## 7. Physics

現行のサブステップ方式を維持する。

Ballの通常速度は経過時間と打球に応じて上限なく成長し、プレイヤーの基本移動速度もこの成長に応じて上昇する。ローカル・オンライン・ダブルス共通。
プレイヤーとBallの通常速度の差は初期値80から徐々に縮まり、20に収束する。成長率は0.7とする（速度差は各エンティティのスケール適用前の値）。
プログレスはBallの通常速度の初期値からの上昇量であり、時間経過と打球の両方による成長を含む。スケール適用前の値で、一時的な速度強化は含まない。ゲームレベルはプログレスを100で割って切り捨てた値で、初期値は0。Ballの基礎ダメージは20＋ゲームレベルとする。ローカル・オンライン・ダブルス共通。

- 合成速度と相対速度から衝突ステップ数を決定する。
- ステップごとに移動、スピン、Haste効果、壁反射、プレイヤー接触、城ダメージを処理する。
- 壁の反射方向と城ダメージクールダウンは現行順序を基準にする。

サーバーは固定 `1/60` 秒のdtを基準とし、クライアント予測のdtとは別に検証する。

## 8. Collision

### 壁

- 上下の壁：Ballを境界へ戻し、垂直速度の符号を反転する。
- 左右：城へ到達時にダメージ判定し、Ballを境界へ戻して水平速度を反転する。

### Playerオーラ

現行のオーラ接触遅延、ロック、摩擦、スピン、スタミナ消費を保持する。

- オーラ内ではスタミナを継続消費する。
- 接触摩擦からスピンレートを生成する。
- スピン蓄積倍率はゲームレベル0〜2で1倍、レベル3で1.1倍となり、以後レベルが1上がるごとに0.1倍ずつ増加する。倍率の上限は設けず、スキル使用時も同様に適用する。実際の旋回速度には従来の上限がある。
- 離脱後、スケール適用前の移動距離101.5で曲がり始め、さらに145進む間に曲がる強さが最大になる。スマッシュ中は進んだ距離の半分をスピン進行に加算し、発動前の進行を維持する。Hasteなど他の加速は実際の速度で距離に反映する。オーラ接触・城到達・Haste斬撃で進行距離をリセットし、上下壁反射では維持する。オンラインではサーバーが距離を管理し、結果の速度を同期する。
- Break中は移動速度・オーラが現行仕様通り減少・無効になる。

### コア

- コア接触時は相対速度を反射する。
- 移動中のプレイヤーがBallを押し込む場合は接触遅延を考慮する。
- Giantの外向きインパルスは現行倍率を保持する。

## 9. Skills

現行のスキルを以下の2系統で扱う。

### 固定スキル

- サブスキルは2枠で使用回数を別々に管理する。Speedのサブスキルは使用回数無制限。
- サブスキルを使用すると1・2枠のクールダウンがともに8秒になる。
- メインスキルは別枠で14秒のクールダウンを持つ。ただしHasteのメインスキルは裂け目生成後3秒で再発動可能になり、ワープ後のクールダウンは8秒。Drinkerのメインスキルは酒瓶ストック制でクールダウンなし。
- Break中はSpeed以外のスキルを使用できない。メインスキルの使用条件・クールダウン・サブスキル使用回数は現行の `Player.use_skill()` を基準にする。
- `Power`：サブは短時間ATK強化、メインは4秒強化。
- `Rainbless`：サブはHP回復＋シールド、メインは継続回復。
- `Speed`：サブはダッシュ、メインは移動速度強化。
- `Giant`：サブはスタミナ回復、メインは一定時間巨大化。
- `Booom`：メインで爆弾を付けたボールは、相手または使用者本人が実際に打ち返したときにも爆発する。オーラに入っただけでは爆発せず、爆発効果の対象は従来どおり相手側のみ。ローカル・オンライン・ダブルス共通。
- `Haste`：サブはスマッシュMAG強化、メインは地点にriftを作り、3秒後にwarpしてslashを発射する。
- `Drinker`：サブは水を飲みHPを6、STを10回復する。メインは最大3本の酒瓶を消費し、1本ごとにアルコール25と7秒間のシールド24を獲得する。シールドは従来どおり不足HP分まで。酒瓶は8秒ごとに1本補充し、飲酒のクールダウンはない。アルコールは最大100、毎秒2.1減少し、10ごとにATKが1上昇する。70を超えている間はシールドを無視して毎秒HPを2失う。入力の有無にかかわらず、アルコールに比例して最大で移動速度の45%の千鳥足速度が周期的に発生し、通常移動やダッシュに加算される。フィールド境界と硬直は従来どおり適用する。アルコールゲージとメインスキル上のジョッキで酔いと酒瓶数を表示する。ローカル・オンライン・ダブルス共通。シールド・HPはダブルスではチーム共有、酒瓶と酔いは各プレイヤー個別。

Drinkerのメインスキル直上にアルコールゲージ、その上に酒瓶数を示すジョッキを表示する。ダブルスでは2段のスキル表示が重ならないよう、Drinkerを含む場合に表示位置を調整する。

アルコールが100に達した瞬間にスタミナを0にし、通常の3秒間のBreakとなる。Break中もアルコールは減少し、70超の自己ダメージを受ける。Drinkerをメインに設定したプレイヤーは、原因にかかわらずBreakから復帰するとアルコールと千鳥足の位相を0に戻し、HPが残っていれば8回復する。オンラインではサーバーが復帰を管理する。

現行のHasteは以下を保持する。

- RIFTの生成後、一定時間経過前の再発動は禁止。
- 再発動で現在位置からriftへ移動し、warp trailを生成する。演出用状態は0.5秒保持し、両端の裂け目は発動から約0.1秒後に閉じ始め、0.22秒かけて閉じる。閉じた後は0.08秒保ってから0.1秒かけて消え、発動から約0.5秒で消滅する。残像は発動後0.22秒で消える。ローカル・オンライン共通で、判定や移動には影響しない。
- 斬撃を発動すると本人のスマッシュを封印する。Ballがプレイヤーのオーラ・コアまたは城に接触すると封印を解除する。Ball強化が距離で切れたり上下の壁に反射しただけでは解除しない。斬撃自体がまだ飛んでいる間は封印解除後もスマッシュを発動できない。失敗した入力ではSPを消費しない。他のプレイヤーのスマッシュはこの条件では封印しない。
- 本人のスマッシュ中はHasteの2段階目を発動できず、ワープ・斬撃・クールダウンは発生しない。裂け目は保持され、スマッシュ終了後に再発動できる。1段階目の裂け目設置は可能。相手のスマッシュ中は通常どおり2段階目を発動できる。ローカル、ダブルス、オンライン共通。
- slashは命中位置に応じて、中央なら敵城方向、端なら最大15度の角度でBallを飛ばす。
- 命中直前の進行方向に関係なく、速さを保ったまま進行方向を決める。
- 命中直前に自城側から敵城側へ進んでいたBallは斬撃の強化量を70%にする。敵城側から来るBallと横方向のBallは従来の強化量とする。減少は速度・城ダメージの強化分に適用し、発射方向は変えない。
- 距離別強度、寿命、最長速度を持つ。

### カードスキル

- heal：HP回復、山札へheal/powerを追加
- power：4秒間ATK＋相手スタミナ消耗増加、山札へpower/speedを追加
- speed：Break解除、スタミナ全回復、4秒移動速度2倍、山札へheal/speedを追加
- Smash Ball：SPから発動し、次のヒットまでBall速度とダメージ倍率を上昇

スキル使用後のカード置換、クールダウン割込み、SPのストック上限は現行挙動を維持する。

## 10. GameRules

### ダメージ

現行の基礎ダメージは次の順序で計算する。

1. Ballの基礎ダメージと攻撃者のATK（初期値10）を加算。
2. Power等の攻撃強化を加算。
3. Smashで倍率を2倍にする。
4. Haste MAGによるボーナスを加える。
5. Haste Ball強化を乗算する。
6. ceilで整数化する。
7. シールドで吸収し、残りをHPから減算する。

Booomの爆発による城ダメージは発動者のATKを基準とし、スタック1・2・3でそれぞれ1.5・2・2.5倍にして切り上げる。Ballの基礎ダメージは含まない。Ballの基礎ダメージは同期済みの経過時間と打球量から算出する。

ダブルスでは現行のダメージ倍率を追加する。

### 勝敗

- 左プレイヤーHPが0以下なら右の勝利。
- 右プレイヤーHPが0以下なら左の勝利。
- サーバーのみが勝敗を確定する。
- クライアントの勝敗表示はサーバーSnapshotに従う。

### 試合状態

MatchStateは以下を保持する。

- tick
- phase
- winner
- elapsed time
- players
- ball
- last_result

現行の勝敗後約3秒でロビーへ戻るタイミングはサーバー側で管理する。

## 11. 入力境界

クライアントからサーバーへ送るのは移動意図とスキルedgeである。

移動は正規化された2軸値とする。現行のマウスは距離に応じた強度、コントローラーはデッドゾーン後のスティック値に変換する。サーバーは移動量を正規化し、速度はサーバー側のPlayer状態から算出する。

スキルedgeは押した瞬間のイベントとして送る。スキルの実行可否、cooldown、残り回数はサーバー側で判定する。
