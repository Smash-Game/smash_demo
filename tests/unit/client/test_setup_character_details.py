"""Character details are shown for both skill roles while selecting."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from smash_demo.client.presentation.theme import CYAN, WHITE, YELLOW
from smash_demo.client.presentation.ui.main_menu import _draw_setup_character_details


class SetupCharacterDetailsTests(unittest.TestCase):
  def test_shows_both_effects_and_highlights_current_role(self):
    pygame = SimpleNamespace(
        Rect=lambda x, y, width, height: SimpleNamespace(
            x=x, y=y, width=width, height=height, centerx=x + width // 2),
        draw=SimpleNamespace(rect=Mock()))
    text = Mock()
    text.get_width.return_value = 100
    font = Mock()
    font.render.return_value = text
    assets = SimpleNamespace(font_s=font, font_m=font, use_jp=True)
    screen = Mock()

    _draw_setup_character_details(pygame, screen, assets, 45, 540,
                                  "Power", ("サブの効果", "メインの効果"), True)
    panel = pygame.draw.rect.call_args_list[0].args[2]
    self.assertEqual((panel.x, panel.y, panel.width, panel.height), (45, 151, 540, 166))
    self.assertEqual([call.args for call in font.render.call_args_list], [
        ("Power", True, WHITE),
        ("メイン時  ATK 20  DEF 10  MAG 10", True, CYAN),
        ("メイン: メインの効果", True, YELLOW),
        ("サブ: サブの効果", True, WHITE),
    ])

    font.reset_mock()
    assets.use_jp = False
    _draw_setup_character_details(pygame, screen, assets, 615, 540,
                                  "Speed", ("dash", "speed boost"), False)
    self.assertEqual([call.args for call in font.render.call_args_list], [
        ("Speed", True, WHITE),
        ("MAIN  ATK 20  DEF 10  MAG 10", True, CYAN),
        ("MAIN: speed boost", True, WHITE),
        ("SUB: dash", True, YELLOW),
    ])


if __name__ == "__main__":
  unittest.main()
