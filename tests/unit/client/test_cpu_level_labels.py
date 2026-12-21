import unittest
from smash_demo.client.app.state import ClientAppState,menu_choices


class CpuLevelLabelTests(unittest.TestCase):
  def test_all_difficulty_names_and_selected_seat(self):
    s = ClientAppState(fixed_mode=True,menu_stage="level")
    for jp,names in ((True,("初心者向け","やさしい","ふつう","強い","ぼけなす")),
                     (False,("Beginner","Easy","Normal","Strong","Bokenasu"))):
      self.assertEqual(menu_choices(s,jp),
                       tuple(f"Lv{i}  {name}" for i,name in enumerate(names,1)))
      s.menu_stage="local"
      s.picker="level"
      self.assertEqual(menu_choices(s,jp),
                       tuple(f"Lv{i} {name}" for i,name in enumerate(names,1)))
      for i,name in enumerate(names,1):
        s.levels[0]=i
        self.assertEqual(s.seat_label(0,jp),f"CPU Lv{i} {name}")
      s.menu_stage="level"

  def test_card_and_doubles_keep_four_named_difficulties(self):
    for doubles in (False,True):
      s=ClientAppState(fixed_mode=False,doubles_mode=doubles,menu_stage="local",picker="level")
      self.assertEqual(menu_choices(s,True),
                       ("Lv1 初心者向け","Lv2 やさしい","Lv3 ふつう","Lv4 強い"))
