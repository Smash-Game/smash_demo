"""共通メニュー描画ヘルパーと遊び方パネル。"""
from smash_demo.client.presentation.theme import CYAN, GREEN, PANEL_BG, RED, WHITE, YELLOW
from smash_demo.shared.rules import CENTER_X, POWER_ATK_BONUS


def draw_howto_panel(
    screen, font_s, font_m, use_jp, pygame_mod=None, center_x: int = CENTER_X,
    key_config=None,
) -> None:
  if pygame_mod is None:
    import pygame as pygame_mod
  panel_w, panel_h = 980, 390
  px = center_x - panel_w // 2
  py = 255
  pygame_mod.draw.rect(screen, PANEL_BG, (px, py, panel_w, panel_h), border_radius=12)
  pygame_mod.draw.rect(screen, CYAN, (px, py, panel_w, panel_h), 2, border_radius=12)
  if key_config is not None:
    move_keys = "/".join(pygame_mod.key.name(key).upper() for key in key_config.keyboard_move_keys)
    skill_keys = "/".join(pygame_mod.key.name(key).upper() for key in key_config.keyboard_skill_keys)
    smash_key = pygame_mod.key.name(key_config.keyboard_skill_keys[3]).upper()
  else:
    move_keys, skill_keys = "W/S/A/D", "1/2/3/4"
    smash_key = "4"

  if use_jp:
    header = font_m.render("【 遊び方・ルールガイド 】", True, YELLOW)
    left_lines = [
        ("■ 勝利条件", YELLOW),
        ("  ボールを弾いて相手の城（左右の壁）に当て、", WHITE),
        ("  先に相手のHP（120）を0にしたら勝利！", WHITE),
        ("", WHITE),
        ("■ 操作方法", YELLOW),
        (f"  1P：{move_keys} または左クリック長押しで移動", WHITE),
        (f"  スキル：{skill_keys}", WHITE),
        ("      カーソルが離れるほど速く移動", WHITE),
        ("  2P：IJKL で移動 ／ 7, 8, 9, 0 でスキル発動", WHITE),
        ("", WHITE),
        ("■ スタミナ と Break（スタン）", YELLOW),
        ("  反射時ST-4（スマッシュは-13）、接触中-5/秒。", WHITE),
        ("  離れて1秒後から毎秒8〜10%回復。試合進行で加速。スピンでも消費。", WHITE),
        ("  STが0になると3秒間 Break状態 になり、", WHITE),
        ("  移動速度が0.1倍に低下＆オーラが無効！", RED),
    ]
    right_lines = [
        ("■ スキルカード（使用後に山札へ新カード追加）", YELLOW),
        ("  [heal]  HPを40回復（山札に heal, power 追加）", GREEN),
        (f"  [power] 4秒間 ATK+{POWER_ATK_BONUS} ＆ 相手の接触ST削り増", RED),
        ("          （山札に power, speed 追加）", WHITE),
        ("  [speed] Break即解除・ST全快・4秒間 速度2倍", CYAN),
        ("          （山札に heal, speed 追加）", WHITE),
        ("", WHITE),
        ("■ SP と スマッシュボール（4枠目）", YELLOW),
        ("  ボール接触で削れたスタミナ分だけSPが溜まる！", WHITE),
        (f"  SPが50（100%）溜まると [{smash_key}] / [0] で発動可能！", YELLOW),
        ("  次にヒットするまで ボール速度2倍 ＆ スマッシュダメージ！", RED),
    ]
  else:
    header = font_m.render("[ HOW TO PLAY & RULES ]", True, YELLOW)
    left_lines = [
        ("WIN CONDITION", YELLOW),
        ("  Hit the ball into the opponent's castle (side wall).", WHITE),
        ("  Reduce the opponent's HP (120) to 0 to win!", WHITE),
        ("", WHITE),
        ("CONTROLS", YELLOW),
        (f"  1P: {move_keys} or Hold Left Click to move", WHITE),
        (f"  Skills: {skill_keys}", WHITE),
        ("      Move faster the further the cursor is", WHITE),
        ("  2P: IJKL to move / 7, 8, 9, 0 Skills", WHITE),
        ("", WHITE),
        ("STAMINA & BREAK (STUN)", YELLOW),
        ("  Hit costs 4 ST (13 vs Smash), aura costs 5/s.", WHITE),
        ("  After 1s away, regen rises from 8% to 10%/s. Spin costs ST.", WHITE),
        ("  At 0 ST: Break for 3s (0.1x speed, no aura!)", RED),
    ]
    right_lines = [
        ("SKILL CARDS (Adds new cards to deck)", YELLOW),
        ("  [heal]  Restore 40 HP (Adds heal, power)", GREEN),
        (f"  [power] +{POWER_ATK_BONUS} ATK & enemy ST drain / 4s", RED),
        ("          (Adds power, speed)", WHITE),
        ("  [speed] Cure Break, Max ST, 2x Speed / 4s", CYAN),
        ("          (Adds heal, speed)", WHITE),
        ("", WHITE),
        ("SP & SMASH BALL (Slot 4)", YELLOW),
        ("  Gain SP equal to Stamina spent on ball hits!", WHITE),
        (f"  At 50 SP (100%), press [{smash_key}] or [0] to activate!", YELLOW),
        ("  2x Ball Speed & boosted smash damage until next hit!", RED),
    ]

  screen.blit(header, (center_x - header.get_width() // 2, py + 15))
  for idx, (text, col) in enumerate(left_lines):
    surf = font_s.render(text, True, col)
    screen.blit(surf, (px + 24, py + 56 + idx * 22))
  for idx, (text, col) in enumerate(right_lines):
    surf = font_s.render(text, True, col)
    screen.blit(surf, (center_x + 24, py + 56 + idx * 26))


def _make_overlay(pygame_mod, geom, alpha: int):
  overlay = pygame_mod.Surface((geom.width, geom.height), pygame_mod.SRCALPHA)
  overlay.fill((0, 0, 0, alpha))
  return overlay


