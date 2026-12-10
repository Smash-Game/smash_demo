import unittest

from smash_demo.client.app.state import ClientAppState
from smash_demo.client.app.scenes.actions import setup_back, setup_confirm, setup_move


class SetupSelectionTests(unittest.TestCase):
  def setUp(self):
    self.state = ClientAppState()

  def test_quick_selection_rejects_duplicates_and_undoes_one(self):
    original = self.state.teams[0][:]
    setup_confirm(self.state, 0)
    setup_confirm(self.state, 0)
    setup_confirm(self.state, 0)
    self.assertEqual(self.state.setup_picks[0], ["Power"])
    self.assertGreater(self.state.setup_error_until[0], 0)
    setup_move(self.state, 0, horizontal=1)
    setup_confirm(self.state, 0)
    self.assertTrue(setup_back(self.state, 0))
    self.assertEqual(self.state.setup_picks[0], ["Power"])
    self.assertEqual(self.state.teams[0], original)
    setup_confirm(self.state, 0)
    setup_move(self.state, 0, horizontal=1)
    setup_confirm(self.state, 0)
    self.assertEqual(self.state.teams[0], ["Speed", "Rainbless", "Power"])
    self.assertEqual(self.state.setup_modes[0], "top")
    self.assertTrue(setup_confirm(self.state, 0))

  def test_individual_selection_swaps_existing_character(self):
    setup_move(self.state, 0, vertical=1)
    setup_confirm(self.state, 0)
    self.state.setup_grid[0] = 0
    setup_confirm(self.state, 0)
    self.assertEqual(self.state.teams[0], ["Speed", "Rainbless", "Power"])
    self.assertEqual(self.state.setup_modes[0], "top")

  def test_players_have_independent_selection(self):
    setup_confirm(self.state, 0)
    setup_confirm(self.state, 0)
    self.assertEqual(self.state.setup_picks[1], [])
    self.assertEqual(self.state.setup_modes[1], "top")

  def test_sub_slots_follow_display_order(self):
    setup_move(self.state, 0, vertical=2)
    setup_confirm(self.state, 0)
    self.state.setup_grid[0] = 3
    setup_confirm(self.state, 0)
    self.assertEqual(self.state.teams[0], ["Power", "Giant", "Speed"])
    setup_move(self.state, 0, vertical=1)
    setup_confirm(self.state, 0)
    self.state.setup_grid[0] = 4
    setup_confirm(self.state, 0)
    self.assertEqual(self.state.teams[0], ["Haste", "Giant", "Speed"])


if __name__ == "__main__":
  unittest.main()
