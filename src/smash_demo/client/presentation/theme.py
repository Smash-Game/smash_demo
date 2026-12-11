"""カラーパレット定数・フォント設定・画像アセット読込（ClientAssets）。"""
from dataclasses import dataclass
import os
import sys

WHITE = (255, 255, 255)
BLACK = (20, 22, 30)
GRAY = (80, 85, 100)
DARK_GRAY = (40, 44, 55)
PANEL_BG = (28, 32, 44)
BLUE = (70, 150, 255)
RED = (255, 85, 85)
GREEN = (80, 220, 120)
YELLOW = (250, 210, 60)
CYAN = (70, 230, 230)
SKILL_COLORS = {
    "heal": (55, 210, 175),
    "power": (245, 65, 45),
    "speed": CYAN,
    "Smash Ball": (66, 18, 112),
    "Power": (245, 65, 45),
    "Rainbless": (45, 165, 220),
    "Speed": (75, 225, 135),
    "Giant": (165, 145, 240),
    "Haste": (200, 115, 255),
    "Booom": (255, 150, 55),
    "Drinker": (225, 165, 65),
}


@dataclass
class ClientAssets:
  font_s: object
  font_m: object
  font_l: object
  use_jp: bool
  p1_img: object
  p2_img: object
  ball_img: object
  smash_ball_img: object
  card_imgs: dict


def load_image_or_none(pygame_mod, filename: str, size: tuple[int, int]):
  path = os.path.join("assets", filename)
  if os.path.exists(path):
    try:
      img = pygame_mod.image.load(path).convert_alpha()
      return pygame_mod.transform.smoothscale(img, size)
    except Exception as exc:
      print(f"画像読み込み失敗 ({filename}): {exc}")
  return None


def setup_fonts(pygame_mod):
  """Load assets/font.ttf first, then OS Japanese fonts, else fallback."""
  custom_font = os.path.join("assets", "font.ttf")
  if os.path.exists(custom_font):
    return (
        pygame_mod.font.Font(custom_font, 15),
        pygame_mod.font.Font(custom_font, 21),
        pygame_mod.font.Font(custom_font, 42),
        True,
    )

  if sys.platform != "emscripten":
    candidates = ["meiryo", "yugothic", "msgothic", "hiraginosans", "notosanscjkjp"]
    for name in candidates:
      path = pygame_mod.font.match_font(name)
      if path:
        return (
            pygame_mod.font.Font(path, 15),
            pygame_mod.font.Font(path, 21),
            pygame_mod.font.Font(path, 42),
            True,
        )

  return (
      pygame_mod.font.SysFont(None, 20),
      pygame_mod.font.SysFont(None, 26),
      pygame_mod.font.SysFont(None, 52),
      False,
  )


def load_assets(pygame_mod, player_core_radius: int, ball_radius: int) -> ClientAssets:
  font_s, font_m, font_l, use_jp = setup_fonts(pygame_mod)
  return ClientAssets(
      font_s=font_s,
      font_m=font_m,
      font_l=font_l,
      use_jp=use_jp,
      p1_img=load_image_or_none(
          pygame_mod, "p1.png", (player_core_radius * 2, player_core_radius * 2)
      ),
      p2_img=load_image_or_none(
          pygame_mod, "p2.png", (player_core_radius * 2, player_core_radius * 2)
      ),
      ball_img=load_image_or_none(
          pygame_mod, "ball.png", (ball_radius * 2, ball_radius * 2)
      ),
      smash_ball_img=load_image_or_none(
          pygame_mod, "smash.png", (ball_radius * 2, ball_radius * 2)
      ),
      card_imgs={
          "heal": load_image_or_none(pygame_mod, "card_heal.png", (110, 85)),
          "power": load_image_or_none(pygame_mod, "card_power.png", (110, 85)),
          "speed": load_image_or_none(pygame_mod, "card_speed.png", (110, 85)),
          "Smash Ball": load_image_or_none(pygame_mod, "card_smash.png", (110, 85)),
      },
  )
