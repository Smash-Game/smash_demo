"""Character details are shown for both skill roles while selecting."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from smash_demo.client.presentation.theme import CYAN, WHITE, YELLOW
from smash_demo.client.presentation.ui.main_menu import _draw_setup_character_details
from smash_demo.shared.rules.characters import CHARACTER_STATS, CharacterStats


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
        ("メイン時  HP 120  ST 51  SPD 370  ATK 22  DEF 9  MAG 9  UPR 96%", True, CYAN),
        ("メイン: メインの効果", True, YELLOW),
        ("サブ: サブの効果", True, WHITE),
    ])

    font.reset_mock()
    assets.use_jp = False
    _draw_setup_character_details(pygame, screen, assets, 615, 540,
                                  "Speed", ("dash", "speed boost"), False)
    self.assertEqual([call.args for call in font.render.call_args_list], [
        ("Speed", True, WHITE),
        ("MAIN  HP 115  ST 54  SPD 370  ATK 16  DEF 9  MAG 13  UPR 108%", True, CYAN),
        ("MAIN: speed boost", True, WHITE),
        ("SUB: dash", True, YELLOW),
    ])

    font.reset_mock()
    with patch.dict(CHARACTER_STATS, {"Speed": CharacterStats(31, 12, 17, 180, 80, 410)}):
      _draw_setup_character_details(pygame, screen, assets, 615, 540,
                                    "Speed", ("dash", "speed boost"), False)
    self.assertIn(("MAIN  HP 180  ST 80  SPD 410  ATK 31  DEF 12  MAG 17  UPR 100%", True, CYAN),
                  [call.args for call in font.render.call_args_list])


if __name__ == "__main__":
  unittest.main()
