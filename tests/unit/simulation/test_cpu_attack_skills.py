"""ボールが敵陣深くにある場合のCPU攻撃スキル判断のテスト。"""
import unittest
from unittest.mock import patch

import game_logic as game
from smash_demo.shared.simulation import cpu_ai


class CpuAttackSkillsTests(unittest.TestCase):
  def decide(self, level, side, skill, ball_x):
    x = 200 if side == 1 else 1000
    cpu = game.Player(side, x, 350, (0, 0, 0), {}, [], None, is_cpu=True,
                      fixed_team=[skill, "Speed", "Giant"])
    cpu.cpu_level = level
    cpu.cpu_skill_think_timer = 0
    ball = game.Ball(None)
    ball.x, ball.y = ball_x, 350
    ball.vx = 100 if side == 1 else -100
    with patch.object(cpu_ai.random, "random", return_value=0.99), \
         patch.object(cpu_ai.random, "uniform", return_value=0.0):
      cpu._cpu_update_skills(0.01, ball)
    return cpu, ball

  def test_high_level_cpu_uses_power_in_enemy_deep_area_on_both_sides(self):
    for side, deep, outside in ((1, 930, 900), (2, 270, 300)):
      for level in (3, 4):
        with self.subTest(side=side, level=level):
          cpu, _ = self.decide(level, side, "Power", deep)
          self.assertGreater(cpu.basic_power_timer, 0)
          cpu, _ = self.decide(level, side, "Power", outside)
          self.assertEqual(cpu.basic_power_timer, 0)

  def test_low_level_cpu_does_not_gain_deep_area_trigger(self):
    for level in (1, 2):
      cpu, _ = self.decide(level, 2, "Power", 270)
      self.assertEqual(cpu.basic_power_timer, 0)

  def test_high_level_cpu_can_use_booom_basic_in_enemy_deep_area(self):
    cpu, ball = self.decide(4, 2, "Booom", 270)
    self.assertEqual(ball.booom_basic_events, [cpu.side])

  def skill_decision(self, team, level, side, vx, *, alcohol=0, hp=game.MAX_HP,
                     ball_x=None, ball_y=350, ball_vy=0, doubles=False, bottles=3,
                     stamina=game.MAX_STAMINA, shield=0, player_x=None):
    x = player_x if player_x is not None else (200 if side == 1 else 1000)
    cpu = game.Player(side, x, 350, (0, 0, 0), {}, [], None, is_cpu=True,
                      fixed_team=team)
    cpu.doubles = doubles
    cpu.cpu_level = level
    cpu.cpu_skill_think_timer = 0
    target_slot = team.index("Booom") if "Booom" in team else team.index("Drinker")
    cpu.slot_cooldowns = [0 if index == target_slot else 10 for index in range(3)]
    cpu.alcohol = alcohol
    cpu.hp = hp
    cpu.stamina = stamina
    if shield:
      cpu.add_shield(shield, 7)
    cpu.drinker_bottles = bottles
    ball = game.Ball(None)
    ball.x, ball.y, ball.vx = (x if ball_x is None else ball_x), 350, vx
    ball.y, ball.vy = ball_y, ball_vy
    with patch.object(cpu_ai.random, "random", return_value=0.99), \
         patch.object(cpu_ai.random, "uniform", return_value=0.0):
      cpu._cpu_update_skills(0.01, ball)
    return cpu, ball

  def test_booom_high_levels_require_enemy_direction_for_both_skills(self):
    for doubles in (False, True):
      for side in (1, 2):
        for level in (3, 4):
          for slot in (0, 2):
            team = ["Booom", "Speed", "Giant"] if slot == 0 else ["Speed", "Giant", "Booom"]
            for direction in (-1, 0, 1):
              vx = direction * (100 if side == 1 else -100)
              with self.subTest(doubles=doubles, side=side, level=level, slot=slot, vx=vx):
                ball_x = 600 if slot == 2 else None
                cpu, ball = self.skill_decision(team, level, side, vx, doubles=doubles,
                                                ball_x=ball_x)
                activated = bool(ball.booom_basic_events) if slot == 0 else ball.booom_owner == cpu.pid
                self.assertEqual(activated, direction == 1)

  def test_booom_low_levels_keep_existing_near_ball_behavior(self):
    for level in (1, 2):
      cpu, ball = self.skill_decision(["Booom", "Speed", "Giant"], level, 1, -100)
      self.assertEqual(ball.booom_basic_events, [cpu.side])

  def test_level_four_booom_main_uses_enemy_deep_opportunity(self):
    for side, deep, vx in ((1, 930, 100), (2, 270, -100)):
      cpu, ball = self.skill_decision(["Speed", "Giant", "Booom"], 4, side, vx, ball_x=deep)
      self.assertEqual(ball.booom_owner, cpu.pid)

  def test_booom_main_waits_for_own_movement_limit(self):
    team = ["Speed", "Giant", "Booom"]
    for doubles in (False, True):
      for level in (3, 4):
        for side, limit, vx in ((1, game.LEFT_MOVE_LIMIT, 100),
                                (2, game.RIGHT_MOVE_LIMIT, -100)):
          for offset, expected in ((-1, False), (0, True), (1, True)):
            ball_x = limit + offset * (1 if side == 1 else -1)
            with self.subTest(doubles=doubles, level=level, side=side, offset=offset):
              cpu, ball = self.skill_decision(team, level, side, vx, ball_x=ball_x,
                                               doubles=doubles)
              self.assertEqual(ball.booom_owner == cpu.pid, expected)

  def test_booom_main_avoids_own_contact_range_in_center(self):
    team = ["Speed", "Giant", "Booom"]
    for side, limit, vx in ((1, game.LEFT_MOVE_LIMIT, 100),
                            (2, game.RIGHT_MOVE_LIMIT, -100)):
      direction = 1 if side == 1 else -1
      for level, distance, expected in ((3, 58, False), (3, 59, True),
                                         (4, 78, False), (4, 79, True)):
        with self.subTest(side=side, level=level, distance=distance):
          cpu, ball = self.skill_decision(team, level, side, vx, ball_x=limit,
                                           player_x=limit - direction * distance)
          self.assertEqual(ball.booom_owner == cpu.pid, expected)

  def test_booom_main_low_level_still_uses_near_ball(self):
    for level in (1, 2):
      cpu, ball = self.skill_decision(["Speed", "Giant", "Booom"], level, 1, 100)
      self.assertEqual(ball.booom_owner, cpu.pid)

  def test_drinker_high_levels_consider_alcohol_after_drinking(self):
    team = ["Speed", "Giant", "Drinker"]
    for level in (3, 4):
      for alcohol, expected in ((44.9, True), (45, True), (45.1, False), (69, False)):
        with self.subTest(level=level, alcohol=alcohol):
          cpu, _ = self.skill_decision(team, level, 1, 100, alcohol=alcohol)
          self.assertEqual(cpu.drinker_bottles == 2, expected)
    cpu, _ = self.skill_decision(team, 2, 1, 100, alcohol=69)
    self.assertEqual(cpu.drinker_bottles, 2)

  def test_drinker_level_four_waits_for_attack_or_useful_defense(self):
    team = ["Speed", "Giant", "Drinker"]
    for side in (1, 2):
      enemy = 100 if side == 1 else -100
      far = 500 if side == 1 else 700
      for vx, hp, ball_x, expected in ((enemy, game.MAX_HP, None, True),
                                       (-enemy, 100, None, True),
                                       (-enemy, game.MAX_HP, None, False),
                                       (0, 100, far, False)):
        with self.subTest(side=side, vx=vx, hp=hp, ball_x=ball_x):
          cpu, _ = self.skill_decision(team, 4, side, vx, hp=hp, ball_x=ball_x)
          self.assertEqual(cpu.drinker_bottles == 2, expected)

  def test_drinker_does_not_drink_without_bottles(self):
    cpu, _ = self.skill_decision(["Speed", "Giant", "Drinker"], 4, 1, 100, bottles=0)
    self.assertEqual(cpu.alcohol, 0)

  def test_drinker_level_four_accepts_risk_to_guard_castle(self):
    team = ["Speed", "Giant", "Drinker"]
    for doubles in (False, True):
      for side, vx, ball_x in ((1, -100, 150), (2, 100, 1050)):
        with self.subTest(doubles=doubles, side=side):
          cpu, _ = self.skill_decision(team, 4, side, vx, alcohol=50, hp=20,
                                       ball_x=ball_x, doubles=doubles)
          self.assertEqual(cpu.drinker_bottles, 2)
          self.assertEqual(cpu.alcohol, 75)
          self.assertGreater(cpu.shield_amount, 0)
          self.assertFalse(cpu.is_broken)

  def test_drinker_emergency_checks_risks_and_available_protection(self):
    team = ["Speed", "Giant", "Drinker"]
    cases = (
        {"level": 3},                    # Level 3 avoids the unsafe drink.
        {"vx": 100},                     # Ball is heading away.
        {"ball_x": 500},                 # Not an imminent castle hit.
        {"hp": 50},                      # HP is not critical.
        {"hp": 3},                       # Alcohol damage itself would be fatal.
        {"alcohol": 75},                 # Another drink would cause Break.
        {"shield": 20},                  # Existing protection covers the hit.
        {"bottles": 0},
    )
    for overrides in cases:
      kwargs = dict(level=4, side=1, vx=-100, alcohol=50, hp=20, ball_x=150)
      kwargs.update(overrides)
      with self.subTest(overrides=overrides):
        cpu, _ = self.skill_decision(team, **kwargs)
        self.assertEqual(cpu.alcohol, kwargs["alcohol"])

  def test_drinker_emergency_considers_blocking_ability(self):
    team = ["Speed", "Giant", "Drinker"]
    for stamina, ball_y, expected in ((game.MAX_STAMINA, 350, False),
                                       (5, 350, True),
                                       (game.MAX_STAMINA, 500, True)):
      with self.subTest(stamina=stamina, ball_y=ball_y):
        cpu, _ = self.skill_decision(team, 4, 1, -300, alcohol=50, hp=20,
                                     ball_x=250, ball_y=ball_y, stamina=stamina)
        self.assertEqual(cpu.drinker_bottles == 2, expected)


if __name__ == "__main__":
  unittest.main()
