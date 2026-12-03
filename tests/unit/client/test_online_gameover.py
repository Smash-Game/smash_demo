"""Tests for online post-match choice generation (rematch vs lobby)."""
import unittest

import main


class OnlineGameoverChoiceTests(unittest.TestCase):
  def test_owner_with_both_players_gets_rematch_lobby_and_leave(self):
    roster = [
        {"id": 1, "room_role": "1P"},
        {"id": 2, "room_role": "2P"},
    ]
    self.assertTrue(main.online_roster_has_matchup(roster))
    self.assertEqual(
        main.online_gameover_choices(True, roster, False, True),
        (
            ("rematch", "再試合"),
            ("lobby", "ロビーに戻る"),
            ("leave", "ルームを退出"),
        ),
    )
    self.assertEqual(
        main.online_gameover_choices(True, roster, False, False),
        (
            ("rematch", "Rematch"),
            ("lobby", "Return to room lobby"),
            ("leave", "Leave room"),
        ),
    )

  def test_owner_without_both_players_gets_lobby_and_leave_only(self):
    roster = [{"id": 1, "room_role": "1P"}]
    self.assertFalse(main.online_roster_has_matchup(roster))
    self.assertEqual(
        main.online_gameover_choices(True, roster, False, True),
        (
            ("lobby", "ロビーに戻る"),
            ("leave", "ルームを退出"),
        ),
    )

  def test_non_owner_gets_lobby_and_leave(self):
    roster = [
        {"id": 1, "room_role": "1P"},
        {"id": 2, "room_role": "2P"},
    ]
    self.assertEqual(
        main.online_gameover_choices(False, roster, False, True),
        (
            ("lobby", "ロビーに戻る"),
            ("leave", "ルームを退出"),
        ),
    )

  def test_disconnected_gets_back_to_room_menu_only(self):
    roster = [
        {"id": 1, "room_role": "1P"},
        {"id": 2, "room_role": "2P"},
    ]
    self.assertEqual(
        main.online_gameover_choices(True, roster, True, True),
        (("leave", "ルームメニューに戻る"),),
    )
    self.assertEqual(
        main.online_gameover_choices(True, roster, True, False),
        (("leave", "Back to room menu"),),
    )


if __name__ == "__main__":
  unittest.main()
