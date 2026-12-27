"""Tutorial curriculum: short qualitative explanations, independent of balance values."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Guide:
  title: tuple[str, str]
  concept: tuple[str, str]
  action: tuple[str, str]
  hint: tuple[str, str]
  focus: str


def guide(title, concept, action, hint, focus):
  return Guide(title, concept, action, hint, focus)


# Difficulty describes learning and execution, never strength.
DIFFICULTY = {"Power": 1, "Giant": 1, "Rainbless": 2, "Speed": 3,
              "Booom": 3, "Shrine Maiden": 3, "Drinker": 4,
              "Poisoner": 4, "Grim Reaper": 5, "Haste": 5}

# The active objective is rendered separately; these cards explain why, and
# name limitations that cannot be inferred just from the animation.
CHARACTER_GUIDES = {
  ("main", "Power"): guide(("攻撃強化", "Attack boost"),
    ("効果中は城への攻撃力と、相手の打球時のST消費が増える。", "While active, castle damage and the opponent's contact ST cost increase."),
    ("強化して球を返そう。", "Activate and return the ball."),
    ("城に届く前に効果が切れると、強化ダメージにはならない。", "If the boost expires before impact, castle damage returns to normal."), "enemy_st"),
  ("sub", "Power"): guide(("短時間の攻撃強化", "Brief attack boost"),
    ("サブでも攻撃力が上がる。メインとは別の強化。", "The sub raises ATK independently of the main."),
    ("サブを発動して球を返そう。", "Activate the sub and return the ball."),
    ("効果が続いている間の着弾が大切。", "The boost must still be active at impact."), "enemy_hp"),
  ("main", "Rainbless"): guide(("時間回復", "Healing over time"),
    ("一瞬ではなく、時間をかけて失ったHPを回復する。", "Lost HP returns gradually rather than instantly."),
    ("メインを使い、HPゲージの伸びを見よう。", "Activate and watch HP refill."),
    ("HPが満タンなら回復の余地がない。", "At full HP there is nothing to restore."), "hp"),
  ("sub", "Rainbless"): guide(("回復と短いシールド", "Heal and shield"),
    ("HPを即時回復し、残りのHP枠にシールドを得る。", "Restore HP immediately and gain a shield in the remaining HP space."),
    ("サブを使い、球を城で受けよう。", "Activate, then let the ball reach your castle."),
    ("青い部分が先に減る。シールドは短時間で消える。", "The blue shield absorbs damage first and expires quickly."), "hp"),
  ("main", "Speed"): guide(("高速移動", "Faster movement"),
    ("一定時間だけ移動が速くなる。攻撃にも守備にも使える。", "Temporarily move faster for both attack and defense."),
    ("発動して離れた球へ移動しよう。", "Activate and move to the distant ball."),
    ("切れると通常速度に戻る。移動先を意識しよう。", "Movement returns to normal when the effect expires."), "ball"),
  ("sub", "Speed"): guide(("方向指定のブリンク", "Directional dash"),
    ("入力方向へ急加速する。移動入力とSTが必要。", "Dash in the held direction; requires movement input and ST."),
    ("方向を入力しながらサブを使おう。", "Hold a direction while activating the sub."),
    ("STを使うので、連続して自由に使えるわけではない。", "Dashing consumes ST and is not freely repeatable."), "st"),
  ("main", "Giant"): guide(("広いオーラ", "Expanded aura"),
    ("打球範囲が広がり、ST消費が軽くなり、回復待ちもなくなる。", "Aura reach increases, ST cost falls and recovery delay disappears."),
    ("巨大化して、核から離れた球も返そう。", "Grow and return a ball away from your core."),
    ("効果が切れるとオーラは元に戻る。", "The aura returns to its normal size when the effect ends."), "aura"),
  ("sub", "Giant"): guide(("スタミナ即時回復", "Instant ST recovery"),
    ("減ったSTをその場で回復する。自然回復を待たなくてよい。", "Restore missing ST instantly without waiting for natural regeneration."),
    ("サブを押し、STの変化を見よう。", "Activate and watch ST rise."),
    ("最大STを超えては回復しない。", "Recovery cannot exceed maximum ST."), "st"),
  ("main", "Haste"): guide(("裂け目・帰還・斬撃", "Rift, return and slash"),
    ("設置地点へ再発動で戻り、敵城方向へ斬撃を放つ。斬撃は球を弾く。", "Recast to return to the rift and emit a slash toward the enemy; it redirects the ball."),
    ("裂け目を置き、離れてから戻ろう。次に斬撃を球に当てよう。", "Place a rift, move away, then return. Next, hit the ball with the slash."),
    ("自分のスマッシュ中は帰還不可。斬撃後は球が人か城に触れるまでスマッシュ不可。", "Cannot return during your own smash; after slashing, smash is sealed until player/castle contact."), "rift"),
  ("sub", "Haste"): guide(("魔力強化", "Smash magic boost"),
    ("一時的にスマッシュの追加ダメージが増える。通常打球の強化ではない。", "Temporarily increases smash bonus damage, not ordinary hit damage."),
    ("サブで強化してからスマッシュを使おう。", "Activate the sub before using smash."),
    ("強化の有効時間とスマッシュの準備状態を確認。", "Check the boost duration and smash readiness."), "sp"),
  ("main", "Booom"): guide(("火薬・装着・爆発", "Charge, attach and detonate"),
    ("火薬が蓄積し、装着した球は接触や再発動で爆発する。火薬が多いほど強い。", "Charges build up. An attached bomb explodes on contact or recast; more charges mean a stronger blast."),
    ("爆弾を付け、相手や城の近くで起爆しよう。", "Attach a bomb and detonate near the opponent or castle."),
    ("爆風は相手のST・回復待ち・動きに影響。城への爆風はDEFを無視する。", "Blast drains enemy ST, delays recovery and disrupts movement; castle blast ignores DEF."), "bomb"),
  ("sub", "Booom"): guide(("回復待ちの妨害", "Delay recovery"),
    ("相手のST回復までの待ち時間が伸びる。", "The opponent's ST regeneration delay becomes longer."),
    ("サブを使い、相手に球を受けさせよう。", "Activate, then make the opponent return the ball."),
    ("STを直接回復する能力ではない。接触後の相手ゲージを見よう。", "It does not restore your ST; watch the opponent's gauge after contact."), "enemy_st"),
  ("main", "Drinker"): guide(("酒瓶と酔い", "Bottles and alcohol"),
    ("酒瓶を消費してシールドと攻撃力を得る。酒瓶は時間で補充される。", "Spend a bottle for shield and ATK. Bottles replenish over time."),
    ("飲んでシールドと酔いゲージを確認しよう。", "Drink and observe the shield and alcohol gauge."),
    ("酔いで移動がぶれ、高すぎるとHPが減り、最大でBreakする。", "Alcohol causes drift; high levels damage HP and maximum alcohol causes Break."), "alcohol"),
  ("sub", "Drinker"): guide(("水による回復", "Water recovery"),
    ("水でHPとSTを同時に即時回復する。", "Water instantly restores both HP and ST."),
    ("サブを使い、両方のゲージを見よう。", "Activate and watch both gauges."),
    ("最大値を超えず、酒の酔いを直接消す効果ではない。", "Recovery is capped and does not directly remove alcohol."), "hp_st"),
  ("main", "Shrine Maiden"): guide(("三種類の加護", "Three blessings"),
    ("力はATK、守はDEF、癒はHP回復。メインは次の加護がカードに表示される。", "Power boosts ATK, Guard boosts DEF, Heal restores HP. The main card previews the next blessing."),
    ("表示された加護を発動し、効果を確認しよう。", "Activate the displayed blessing and observe its effect."),
    ("発動すると次の加護が抽選される。同じ加護が続かない。", "Activation rolls the next blessing, never the same one twice in succession."), "blessing"),
  ("sub", "Shrine Maiden"): guide(("ランダムな加護", "Random blessing"),
    ("サブでは使用時に加護が決まる。力・守・癒のいずれか。", "The sub rolls Power, Guard or Heal at activation."),
    ("サブを使い、実際に得た加護を確認しよう。", "Activate and see which blessing you received."),
    ("得られる効果は選べない。効果中はカードやステータスを確認。", "You cannot choose the result; check the card and your stats."), "blessing"),
  ("main", "Grim Reaper"): guide(("血の力と成長", "Blood and growth"),
    ("初期能力は低い。双方のHP減少・スマッシュ・一部のサブ使用で血が蓄積し、GLvも血Lvに寄与する。", "Starts with reduced stats. HP loss on either side, smashes and limited sub uses build blood; game level also contributes."),
    ("血の力が使える状態でメインを発動しよう。", "Activate the main once blood power is available."),
    ("GLvの条件あり。強化は一時的で、再使用にはスマッシュが必要。", "Requires game-level progress. The boost is temporary and reactivation requires smashes."), "blood"),
  ("sub", "Grim Reaper"): guide(("攻撃と吸血", "Attack and lifesteal"),
    ("攻撃力が上がり、相手に実際に与えたHPダメージの一部を回復する。", "Raises ATK and heals a portion of actual enemy HP damage dealt."),
    ("サブを使って敵城に攻撃を当てよう。", "Activate the sub and land an attack on the enemy castle."),
    ("シールドに吸収された分はHPダメージではない。", "Damage absorbed by shields is not HP damage."), "hp_st"),
  ("main", "Poisoner"): guide(("毒・ガス・増幅", "Poison, gas and amplification"),
    ("通常ATKは低いが、城への攻撃で毒を付ける。毒は時間差でHPを削る。", "Lower normal ATK, but castle attacks can poison. Poison drains HP over time."),
    ("メインを使い、球の毒ガスと敵HPを確認しよう。", "Activate the main and watch ball gas and enemy HP."),
    ("強化中は全能力が上がり、既存毒も増幅し、パッシブの待ち時間を無視。ガスは残留し、毒は単純加算されない。", "Stats rise; existing poison is amplified and passive recharge is bypassed. Gas lingers; poison does not simply stack."), "poison"),
  ("sub", "Poisoner"): guide(("次の城攻撃に毒", "Poison the next castle attack"),
    ("サブで毒を準備し、有効時間内の次の城攻撃に付与する。", "Prime poison with the sub; the next castle attack within its window applies it."),
    ("発動して敵城に球を当てよう。", "Activate and land a castle hit."),
    ("毒量は命中時のMAGで決まり、後から時間差で減る。", "Poison uses MAG at impact and deals delayed damage."), "poison"),
}

# Extra controlled situations are kept separate from the main/sub equipment
# slots. They still use real collision / ability state, not simulated results.
EXTRA_GUIDES = {
  ("main", "Haste"): (guide(("斬撃で球を弾く", "Redirect with the slash"), ("帰還と同時に敵城方向に斬撃が出る。球に当たると軌道と速度が変化する。", "Returning emits a slash toward the enemy. Contact changes ball direction and speed."), ("裂け目を設置し、離れて待つ。右奥から飛ぶ球が枠に入ったら帰還。", "Place a rift, move away, then return as the moving ball enters the zone."), ("斬撃が当たった後も、敵城への着弾とHPの変化まで見届けよう。", "After slash contact, watch the shot reach the castle and reduce HP."), "rift"),),
  ("main", "Power"): (guide(("城への強化攻撃", "Boosted castle hit"), ("発動時だけでなく着弾時の強化が重要。", "The boost must remain active when the ball lands."), ("強化中に敵城へ当てよう。", "Hit the enemy castle while boosted."), ("先に球を返してから発動してもよい。", "You can activate after returning the ball."), "enemy_hp"),),
  ("main", "Giant"): (guide(("通常では届かない球", "Reach beyond normal aura"), ("核に触れなくても、オーラの範囲で球を捉えられる。", "The aura can reach balls without reaching the core."), ("巨大化して横にずれた球を拾おう。", "Grow and reach the offset ball."), ("拡大した円の内側に球を入れよう。", "Bring the ball inside the expanded circle."), "aura"),),
  ("main", "Booom"): (guide(("城への爆風", "Castle blast"), ("爆風が城に届けば、通常の打球とは別のダメージを与える。", "A blast reaching the castle deals damage separately from the ball hit."), ("爆弾を付けて敵城の近くで爆発させよう。", "Attach and explode near the enemy castle."), ("爆弾の色と起爆可能の表示を確認。", "Watch the bomb and recast-ready indicator."), "bomb"),),
  ("main", "Drinker"): (guide(("飲みすぎとBreak", "Overload and Break"), ("酔いが上限に達するとBreak。回復後は酔いが消える。", "Maximum alcohol triggers Break; recovery clears alcohol."), ("練習用に酔いが高い状態。もう一度飲んで変化を見よう。", "Alcohol is preset high for practice. Drink once more and observe."), ("実戦では酔いと酒瓶を確認して使おう。", "In a match, check alcohol and bottle availability."), "alcohol"),),
  ("main", "Shrine Maiden"): (guide(("守の加護", "Guard blessing"), ("守は通常の城へのダメージを軽減する。", "Guard reduces ordinary castle damage."), ("守を発動して城への着弾を見よう。", "Activate Guard and observe a castle hit."), ("カードの加護を確認してから発動。", "Read the blessing on the card before activating."), "hp"), guide(("癒の加護", "Heal blessing"), ("癒はHPを時間で回復する。", "Heal restores HP over time."), ("癒を発動してHP回復を見よう。", "Activate Heal and observe HP recovery."), ("HPに減少分があると変化を確認できる。", "Missing HP makes the effect visible."), "hp")),
  ("main", "Grim Reaper"): (guide(("血を獲得する", "Earn blood"), ("自分だけでなく敵のHPが減った時にも血が増える。", "Blood increases when either castle loses HP."), ("球を返して相手の城へ当てよう。", "Return the ball into the enemy castle."), ("血Lvとステータスの表示に注目。", "Watch blood level and stats."), "blood"),),
  ("main", "Poisoner"): (guide(("パッシブの毒", "Passive poison"), ("メイン未使用でも城に当てると毒が付く。再付与には待ち時間がある。", "The passive poisons even without the main. It has a recharge delay."), ("スキルなしで敵城に当て、毒の継続ダメージを見よう。", "Hit the enemy castle without using a skill and observe poison."), ("敵HPと毒の表示に注目。", "Watch enemy HP and poison status."), "poison"),),
}


def lesson_guide(kind, character, variant=0):
  if not character:
    return None
  if variant:
    return EXTRA_GUIDES[(kind, character)][variant - 1]
  return CHARACTER_GUIDES[(kind, character)]


def exercise_count(kind, character):
  return 1 + len(EXTRA_GUIDES.get((kind, character), ()))


# Extra pages teach the cues that matter BEFORE an input. Simple one-action
# skills already have a sufficient comparison and do not acquire filler pages.
def preparation_pages(kind, character, variant=0):
  if character is None:
    return {"sp": ("smash_ready",), "smash": ("smash_ready",),
            "subs": ("shared_subs",)}.get(kind, ())
  if character == "Haste":
    if kind == "main":
      return ("haste_card", "haste_slash") if variant else ("haste_card",)
    return ("smash_ready",)
  if character == "Booom" and kind == "main":
    return ("bomb_card",)
  if character == "Speed" and kind == "sub":
    return ("dash_direction",)
  if character == "Drinker" and kind == "main" and not variant:
    return ("alcohol",)
  if character == "Shrine Maiden" and kind == "main" and not variant:
    return ("blessing_cards",)
  if character == "Grim Reaper" and kind == "main" and not variant:
    return ("blood_ready",)
  if character == "Poisoner":
    if kind == "main" and not variant:
      return ("poison_status",)
    if kind == "sub":
      return ("poison_sub",)
  return ()
