import unittest
from smash_demo.client.app.state import ClientAppState,menu_choices

class CpuLevelLabelTests(unittest.TestCase):
  def test_level_five_display_name(self):
    s = ClientAppState(fixed_mode=True,menu_stage="level")
    for jp,name in ((True,"ぼけなす"),(False,"Bokenasu")):
      self.assertEqual(menu_choices(s,jp)[4],f"Lv5  {name}")
      s.menu_stage="local"
      s.picker="level"
      s.levels[0]=5
      self.assertEqual(menu_choices(s,jp)[4],f"Lv5 {name}")
      self.assertEqual(s.seat_label(0,jp),f"CPU Lv5 {name}")
      s.levels[0]=4
      self.assertEqual(s.seat_label(0,jp),"CPU Lv4")
      s.menu_stage="level"
