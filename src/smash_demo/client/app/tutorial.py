"""Local, objective-based practice using the normal match simulation."""
from dataclasses import dataclass
import math

from smash_demo.shared.rules import CHARACTERS, MAX_SP
from smash_demo.shared.simulation import determine_winner
from smash_demo.client.app.tutorial_guides import exercise_count, preparation_pages

@dataclass
class Tutorial:
  saved_teams: list
  saved_modes: tuple
  index: int = 0
  phase: int = 0
  cleared_for: float = 0.0
  complete: bool = False
  start_position: tuple = (0.0, 0.0)
  mode: str = "intro"
  initial_hp: float = 0.0
  initial_stamina: float = 0.0
  activation_hits: int = 0
  target_hp: float = 0.0
  clear_selection: int = 0
  initial_sub_uses: int = 0
  successes: int = 0
  attempts: int = 0
  attempt_elapsed: float = 0.0
  feedback: str = ""
  dash_window: float = 0.0
  tracked_phase: int = 0
  phase_elapsed: float = 0.0
  last_hp: float = 0.0
  last_stamina: float = 0.0
  last_opponent_hp: float = 0.0
  solo: bool = False
  last_shield: float = 0.0
  absorbed: float = 0.0
  success_ready: bool = False
  success_wall_seen: bool = False
  success_waits_for_ball: bool = False
  category: str | None = None
  category_cursor: int = 0
  show_opponent_hp: bool = False
  comparison: object = None
  comparison_no_ball: bool = False
  course: bool = False
  variant: int = 0
  initial_blood: float = 0.0
  initial_enemy_st: float = 0.0
  poison_due: float = 0.0
  retry_count: int = 0
  serve_delay: float = 0.0
  demo: object = None
  demo_render: object = None
  retry_reason: str = ""
  success_summary: tuple = ()
  teaching_page: int = 0
  teaching_render: object = None
  serve_gate: str = ""
  play_elapsed: float = 0.0


# Basic actions precede a main and a sub lesson for every character.
LESSONS = (("move", None), ("hit", None), ("defend", None), ("lose", None), ("goal", None),
           ("stamina", None), ("break", None), ("sp", None),
           ("smash", None), ("subs", None), ("match", None)) + tuple(
    (kind, character) for character in CHARACTERS for kind in ("main", "sub")
)


def category_indices(category):
  return [i for i, (_, character) in enumerate(LESSONS)
          if (character is None) == (category == "basic")]


def selection_indices(category):
  """One card per character; basic chapters remain directly selectable."""
  return [i for i in category_indices(category) if category == "basic" or LESSONS[i][0] == "main"]


def course_indices(tutorial):
  kind, character = LESSONS[tutorial.index]
  if character is None:
    return category_indices("basic")
  return [i for i, (_, name) in enumerate(LESSONS) if name == character]


def start_course(app, assets, pygame_mod):
  app.tutorial.course = True
  app.tutorial.variant = 0
  setup_lesson(app, assets, pygame_mod)


def select_tutorial_category(app, category):
  app.tutorial.category = category
  app.tutorial.index = category_indices(category)[0]


def tutorial_selection_back(app):
  if app.tutorial.category is None:
    from smash_demo.client.app.scenes.actions import back_to_title
    back_to_title(app)
  else:
    app.tutorial.category_cursor = 0 if app.tutorial.category == "basic" else 1
    app.tutorial.category = None


def start_tutorial(app, assets, pygame_mod):
  app.tutorial = Tutorial([list(team) for team in app.teams],
                          (app.fixed_mode, app.doubles_mode, app.p2_is_cpu, app.online_mode))
  app.fixed_mode, app.doubles_mode, app.p2_is_cpu, app.online_mode = True, False, False, False
  setup_lesson(app, assets, pygame_mod)
  show_stage_select(app)


def show_stage_select(app):
  t = app.tutorial
  if t.category == "character" and LESSONS[t.index][1] is not None:
    t.index = LESSONS.index(("main", LESSONS[t.index][1]))
  t.course, t.variant = False, 0
  t.demo = t.demo_render = t.teaching_render = None
  t.teaching_page = 0
  app.tutorial.mode = "select"
  app.tutorial.complete = False
  app.state = "tutorial_select"


def move_stage_selection(app, horizontal=0, vertical=0):
  t = app.tutorial
  if t.category is None:
    if horizontal or vertical:
      t.category_cursor = (t.category_cursor + (horizontal or vertical)) % 2
    return
  indices = selection_indices(t.category)
  if t.index not in indices:
    t.index = indices[0]
  position = indices.index(t.index)
  if horizontal:
    column = position % 3
    if 0 <= column + horizontal < 3 and 0 <= position + horizontal < len(indices):
      position += horizontal
  if vertical:
    position = max(0, min(len(indices) - 1, position + vertical * 3))
  t.index = indices[position]


def end_tutorial(app):
  tutorial = getattr(app, "tutorial", None)
  if tutorial is None:
    return
  app.teams = tutorial.saved_teams
  app.fixed_mode, app.doubles_mode, app.p2_is_cpu, app.online_mode = tutorial.saved_modes
  app.tutorial = None


def setup_lesson(app, assets, pygame_mod):
  app.tutorial.retry_count = 0
  app.tutorial.successes = 0
  app.tutorial.attempts = 0
  app.tutorial.comparison = None
  app.tutorial.comparison_no_ball = False
  setup_attempt(app, assets, pygame_mod, intro=True)


def setup_attempt(app, assets, pygame_mod, intro=False, feedback=""):
  from smash_demo.client.app.match_factory import create_match_entities
  tutorial = app.tutorial
  kind, character = LESSONS[tutorial.index]
  character = character or "Power"
  others = [name for name in CHARACTERS if name != character]
  app.teams[0] = ([character, others[0], others[1]] if kind == "sub"
                  else [others[0], others[1], character])
  if tutorial.course:
    # Keep practice independent from the user's saved opponent composition.
    app.teams[1] = ["Rainbless", "Speed", "Power"]
    tutorial.comparison_no_ball = False
  create_match_entities(pygame_mod, app, assets)
  app.state, app.winner, app.show_help_in_game = "playing", None, False
  tutorial.phase, tutorial.cleared_for = 0, 0.0
  tutorial.serve_delay = 0.0
  tutorial.serve_gate = ""
  tutorial.play_elapsed = 0.0
  tutorial.teaching_page = 0
  tutorial.teaching_render = None
  tutorial.poison_due = 0.0
  tutorial.mode = "intro" if intro else "active"
  tutorial.clear_selection = 0
  tutorial.attempts += 1
  tutorial.attempt_elapsed = 0.0
  tutorial.dash_window = 0.0
  tutorial.tracked_phase = 0
  tutorial.phase_elapsed = 0.0
  tutorial.feedback = feedback
  tutorial.demo = tutorial.demo_render = None
  tutorial.success_summary = ()
  if not feedback:
    tutorial.retry_reason = ""
  tutorial.absorbed = 0.0
  tutorial.success_ready = False
  tutorial.success_wall_seen = False
  tutorial.success_waits_for_ball = False
  tutorial.start_position = (app.p1.x, app.p1.y)
  # Vary the incoming angle between lessons while keeping the ball in play.
  side = -1 if (tutorial.index + tutorial.attempts) % 2 else 1
  app.ball.x = app.geometry.center_x + 10
  app.ball.y = app.geometry.center_y_int + side * 32
  app.ball.vx = -app.ball.normal_speed * 0.985
  app.ball.vy = -side * app.ball.normal_speed * 0.17
  tutorial.solo = kind in ("move", "hit", "defend", "lose", "goal", "stamina", "break", "sp", "smash", "subs") or (kind == "sub" and character == "Rainbless")
  tutorial.show_opponent_hp = kind == "goal"
  app.p2.is_cpu = not tutorial.solo
  if tutorial.solo:
    app.p2.x = app.geometry.width + 200
  if kind in ("defend", "lose") or (kind == "sub" and character == "Rainbless"):
    # This shot misses the player and reaches their castle while the shield
    # is active, so the player sees the real damage absorption in the HUD.
    app.ball.x = app.geometry.center_x
    app.ball.y = app.geometry.field_top + 60
    app.ball.vx = -app.ball.normal_speed
    app.ball.vy = 0.0
  app.p2.cpu_level = 1 if kind in ("hit", "smash", "subs") else 2
  app.p1.sp = MAX_SP if kind == "smash" or (kind == "sub" and character == "Haste") else 0.0
  if kind == "goal":
    # One successful shot demonstrates HP reaching zero without a long drill.
    app.p2.hp = 20
  if kind == "lose":
    app.p1.hp = 20
  if kind == "break":
    app.p1.stamina = 2
  if kind == "sp":
    app.p1.sp = MAX_SP - 3
  if kind == "subs":
    # Leave room for both the Rainbless heal and its temporary shield.
    app.p1.hp = app.p1.max_hp - 50
  elif character in ("Rainbless", "Drinker", "Shrine Maiden"):
    app.p1.hp = app.p1.max_hp - 30
  if character in ("Speed", "Giant", "Drinker"):
    app.p1.stamina = 25
  if character == "Grim Reaper":
    from smash_demo.shared.rules.ball import GAME_LEVEL_PROGRESS_INTERVAL, BALL_SPEED_PER_HIT
    app.ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    app.p1.hp = app.p1.max_hp - 30
    app.p2.hp = app.p2.max_hp - 30
    tutorial.show_opponent_hp = True
  tutorial.initial_hp, tutorial.initial_stamina = app.p1.hp, app.p1.stamina
  tutorial.last_hp, tutorial.last_stamina = app.p1.hp, app.p1.stamina
  tutorial.last_opponent_hp = app.p2.hp
  tutorial.last_shield = 0.0
  tutorial.activation_hits = 0
  tutorial.target_hp = app.p2.hp
  tutorial.initial_sub_uses = app.p1.basic_uses[0]
  tutorial.initial_blood = app.p1.blood_points
  tutorial.initial_enemy_st = app.p2.stamina
  if tutorial.course:
    configure_course_attempt(app)
    tutorial.start_position = (app.p1.x, app.p1.y)
    tutorial.initial_hp, tutorial.initial_stamina = app.p1.hp, app.p1.stamina
    tutorial.target_hp = app.p2.hp
    tutorial.last_hp, tutorial.last_stamina = app.p1.hp, app.p1.stamina
    tutorial.last_opponent_hp = app.p2.hp


def configure_course_attempt(app):
  """Preset a repeatable practice situation; never alter the shared rules."""
  t, p, enemy, ball = app.tutorial, app.p1, app.p2, app.ball
  kind, character = LESSONS[t.index]
  g = app.geometry
  t.serve_delay = 1.2
  # Most initial drills have a predictable straight serve, so a failed
  # timing can be retried without a long rally or a random opponent.
  def solo():
    t.solo = True
    enemy.is_cpu = False
    enemy.x = g.width + 200
    t.show_opponent_hp = True

  def serve(y=None, toward_enemy=False):
    ball.x = g.center_x
    ball.y = p.y if y is None else y
    ball.vx = ball.normal_speed * (1 if toward_enemy else -1)
    ball.vy = 0

  if kind in ("hit", "goal", "stamina", "break", "sp", "smash"):
    serve()
    if kind == "hit":
      ball.y = p.y + (32 if t.retry_count and t.retry_count % 2 else 0)
  if kind == "subs":
    # The two skills can be learned without an unrelated moving ball.
    t.comparison_no_ball = True
  if kind == "match":
    # A real short match rather than counting damage events through auto-heal.
    enemy.hp = min(30, enemy.max_hp)
    enemy.cpu_level = 1
    p.hp = p.max_hp
    t.show_opponent_hp = True
    serve()
  if character is None:
    return
  t.show_opponent_hp = True
  if character == "Haste" and kind == "main":
    solo()
    # First return to the rift, then a second controlled slash exercise.
    t.comparison_no_ball = True
    serve()
    if t.variant:
      t.comparison_no_ball = False
      ball.x = g.field_right - 120
      t.serve_gate = "haste_ready"
  elif character == "Speed" and kind == "main":
    solo()
    serve(p.y + 115)
  elif character == "Giant" and kind == "main":
    solo()
    serve(p.y + (70 if t.variant else 0))
  elif character == "Power":
    # Start with a visible, stationary ball until the skill is active.
    p.x += 65
    if t.variant or kind == "sub":
      solo()
      serve()
    else:
      # Hit a stationary opponent so the ST-cost bonus is visible.
      enemy.is_cpu = False
      serve()
  elif character == "Booom" and kind == "main":
    from smash_demo.shared.rules.skills import BOOOM_MAX_STACKS
    p.booom_stacks = BOOOM_MAX_STACKS if t.variant else 1
    if t.variant:
      solo()
      serve(toward_enemy=True)
    else:
      enemy.is_cpu = False
      serve(toward_enemy=True)
  elif character == "Booom" and kind == "sub":
    enemy.is_cpu = False
    serve(toward_enemy=True)
  elif character in ("Rainbless", "Drinker") and (kind == "sub" or character == "Rainbless" or t.variant):
    solo()
    if character == "Rainbless" and kind == "sub":
      serve(g.field_top + 60)
      ball.x = g.center_x
    else:
      t.comparison_no_ball = True
    if character == "Drinker" and t.variant:
      from smash_demo.shared.rules.skills import DRINKER_ALCOHOL_MAX
      p.alcohol = DRINKER_ALCOHOL_MAX
  elif character == "Giant" and kind == "sub":
    solo()
    t.comparison_no_ball = True
  elif character == "Shrine Maiden":
    solo()
    if kind == "main":
      p.miko_next = t.variant
      if t.variant == 1:
        serve(g.field_top + 60)
      else:
        t.comparison_no_ball = True
    else:
      t.comparison_no_ball = True
  elif character == "Grim Reaper":
    solo()
    serve()
    if kind == "main" and not t.variant:
      from smash_demo.shared.rules.skills import GRIM_BLOOD_THRESHOLD
      p.blood_points = GRIM_BLOOD_THRESHOLD
      t.comparison_no_ball = True
      t.initial_blood = p.blood_points
  elif character == "Poisoner":
    solo()
    serve()
  elif character == "Haste" and kind == "sub":
    solo()
    serve()
  if kind == "sub" and character == "Speed":
    solo()
    serve(p.y + 120)
    # This dash drill starts with the ball already visible at the test
    # distance; direction input + dash releases it, not a reaction test.
    ball.x = p.x + 100
    t.serve_gate = "dash"
  elif character == "Booom" and kind == "main":
    t.serve_gate = "bomb"
  elif character == "Haste" and kind == "sub":
    t.serve_gate = "magic"
  elif character == "Power":
    t.serve_gate = "power"
  elif character == "Giant" and kind == "main":
    t.serve_gate = "giant"
  elif character == "Speed" and kind == "main":
    t.serve_gate = "speed"
  elif character == "Rainbless" and kind == "sub":
    t.serve_gate = "shield"
  elif character == "Drinker" and kind == "main" and not t.variant:
    t.serve_gate = "drink"
  elif character == "Shrine Maiden" and kind == "main" and t.variant == 1:
    t.serve_gate = "guard"
  elif character == "Grim Reaper" and kind == "sub":
    t.serve_gate = "lifesteal"
    # A short buff: don't spend most of it waiting on a long serve.
    ball.x = p.x + 125
  elif character == "Poisoner" and not (kind == "main" and t.variant):
    t.serve_gate = "poison"
  elif character == "Booom" and kind == "sub":
    t.serve_gate = "debuff"


def teaching_last_page(t):
  return len(preparation_pages(*LESSONS[t.index], t.variant))


def move_teaching_page(t, delta):
  if t.course and t.mode in ("intro", "review"):
    t.teaching_page = max(0, min(teaching_last_page(t), t.teaching_page + delta))


def open_teaching_review(t):
  t.teaching_page = teaching_last_page(t)
  t.mode = "review"


def haste_result_review(t):
  return bool(t and t.course and LESSONS[t.index] == ("main", "Haste") and t.variant)


# A visible timing zone inside the real slash's hit window, in world pixels.
# The serve and the slash retain their normal velocities and hitboxes.
HASTE_PRACTICE_MIN = 75
HASTE_PRACTICE_MAX = 165


def haste_practice_in_range(app):
  p, b = app.p1, app.ball
  return bool(p.haste_rift and not app.tutorial.serve_gate and b.vx < 0
              and HASTE_PRACTICE_MIN <= b.x - p.haste_rift[0] <= HASTE_PRACTICE_MAX)


def manual_result_review(t):
  if not (t and t.course):
    return False
  kind, character = LESSONS[t.index]
  return (haste_result_review(t) or kind=="main" and character=="Booom"
          or kind=="sub" and character=="Rainbless" or character=="Poisoner"
          or kind=="smash")


def tutorial_ball_held(app):
  t = getattr(app, "tutorial", None)
  return bool(t and getattr(t,"course",False) and t.mode == "active" and getattr(t,"serve_gate",""))


def _release_gate(app):
  t, p, b = app.tutorial, app.p1, app.ball
  gate = t.serve_gate
  if not gate:
    return
  released = {
      "haste_ready": t.phase == 2 and p.haste_rift is not None and p.slot_cooldowns[2] <= 0,
      "dash": p.dash_timer > 0,
      "power": p.power_timer > 0 or p.basic_power_timer > 0,
      "giant": p.giant_timer > 0,
      "speed": p.speed_timer > 0,
      "shield": p.shield_amount > 0,
      "drink": p.shield_amount > 0,
      "guard": p.miko_timers[1] > 0,
      "lifesteal": p.grim_sub_timer > 0,
      "poison": p.poison_main_timer > 0 or p.poison_sub_timer > 0,
      "debuff": app.p2.booom_debuff_timer > 0 or bool(b.booom_basic_events),
      "magic": p.haste_mag_timer > 0,
      "bomb": b.booom_owner == p.pid,
      "detonate": b.booom_remote_requested,
      "smash": b.smash_owner == p.pid,
  }.get(gate, False)
  if released:
    t.serve_gate = ""
    # Input and flight must start together for short windows and dashes.
    # The ball was already visible and stationary before the input.
    t.serve_delay = 0.0
    t.play_elapsed = 0.0




def tutorial_confirm(app, assets, pygame_mod):
  """Start an explanation, or advance only after the player confirms a clear."""
  t = app.tutorial
  if t.mode == "review":
    t.mode = "active"
  elif t.mode == "intro":
    if t.course and t.teaching_page < teaching_last_page(t):
      move_teaching_page(t, 1)
      return
    if LESSONS[t.index][1] is not None and not t.course:
      from smash_demo.client.app.tutorial_comparison import begin_comparison
      begin_comparison(app, assets, pygame_mod)
    else:
      t.mode = "active"
  elif t.mode == "comparison_ready":
    t.mode = "comparison_active"
  elif t.mode == "comparison_between":
    from smash_demo.client.app.tutorial_comparison import setup_comparison_round
    setup_comparison_round(app, assets, pygame_mod, 1)
  elif t.mode == "comparison_transition":
    t.mode = "comparison_active"
  elif t.mode == "comparison_failed":
    from smash_demo.client.app.tutorial_comparison import setup_comparison_round
    setup_comparison_round(app, assets, pygame_mod, t.comparison.round)
  elif t.mode == "comparison_result":
    t.comparison_no_ball = False
    setup_attempt(app, assets, pygame_mod, intro=False)
  elif t.mode == "success" and t.success_ready:
    if t.course:
      next_course_step(app, assets, pygame_mod)
    else:
      t.mode = "cleared"
  elif t.mode == "cleared":
    if t.clear_selection == 2:
      show_stage_select(app)
      return
    if t.clear_selection == 1:
      setup_lesson(app, assets, pygame_mod)
      return
    category = t.category or ("basic" if LESSONS[t.index][1] is None else "character")
    indices = course_indices(t)
    if t.index == indices[-1]:
      t.complete = True
      t.mode = "complete"
    else:
      t.index = indices[indices.index(t.index) + 1]
      setup_lesson(app, assets, pygame_mod)
  elif t.mode == "complete":
    show_stage_select(app)


def next_course_step(app, assets, pygame_mod):
  t = app.tutorial
  kind, character = LESSONS[t.index]
  if t.variant + 1 < exercise_count(kind, character):
    t.variant += 1
    t.retry_count = 0
    t.comparison_no_ball = False
    setup_attempt(app, assets, pygame_mod, intro=True)
    return
  sequence = course_indices(t)
  if t.index == sequence[-1]:
    t.mode, t.complete = "complete", True
    return
  t.index = sequence[sequence.index(t.index) + 1]
  t.variant = 0
  setup_lesson(app, assets, pygame_mod)
  # Each new concept gets its own visual explanation, never two practice rounds.


def prepare_tutorial_tick(app):
  """Keep the recovery exercise available while the player reads and aims."""
  t = app.tutorial
  if t is not None and t.mode == "active":
    if t.course:
      _release_gate(app)
    kind, character = LESSONS[t.index]
    if kind == "sub" and character in ("Giant", "Drinker") and app.p1.slot_cooldowns[0] <= 0:
      app.p1.stamina_regen_delay = max(app.p1.stamina_regen_delay, 0.2)
    if kind == "break" and t.phase == 0:
      app.p1.stamina_regen_delay = max(app.p1.stamina_regen_delay, 0.2)
  elif (t is not None and t.mode == "comparison_active" and t.comparison.profile == "recovery"
        and t.comparison.round == 1 and not t.comparison.used):
    app.p1.stamina_regen_delay = max(app.p1.stamina_regen_delay, 0.2)


def tutorial_locks_player_movement(tutorial, ball=None, player=None):
  """Lock 1P only in observation steps; skill and confirmation inputs stay usable."""
  if tutorial is None:
    return False
  # Never cancel a dash or prevent the player from experiencing Break's
  # reduced movement speed, even if an observation state begins mid-motion.
  if player is not None and (player.dash_timer > 0 or player.is_broken):
    return False
  kind, character = LESSONS[tutorial.index]
  if tutorial.mode == "success":
    return kind in ("defend", "lose") or (kind == "sub" and character == "Rainbless")
  if tutorial.mode == "comparison_active":
    comparison = tutorial.comparison
    return (comparison.profile in ("recovery", "shield", "enemy_stamina")
            or (comparison.profile == "castle" and comparison.character == "Power"
                and comparison.kind == "main" and comparison.phase == 1))
  if tutorial.mode != "active":
    return False
  if tutorial.course and character == "Shrine Maiden" and tutorial.variant == 1 and kind == "main":
    return True
  return (kind in ("defend", "lose")
          or (kind == "subs" and tutorial.phase == 0)
          or (kind == "sub" and character == "Rainbless"))


def recover_practice_health(app, dt):
  """Preserve visible damage while keeping combat lessons playable indefinitely."""
  t = app.tutorial
  if t is None or t.mode not in ("active", "success"):
    return
  kind, character = LESSONS[t.index]
  if t.course:
    # Preserve cause/effect (healing, poison, lifesteal, blood and damage).
    # Failed attempts are reset as a whole rather than silently healing HP.
    return
  for player in (app.p1, app.p2):
    if (player is app.p2 and kind == "goal") or (player is app.p1 and kind == "lose"):
      continue
    if player is app.p1 and (kind in ("subs", "defend") or character in ("Rainbless", "Shrine Maiden") or (kind == "sub" and character == "Drinker")):
      player.hp = max(1.0, player.hp)
    else:
      player.hp = min(player.max_hp, max(1.0, player.hp) + 18.0 * dt)
  t.last_opponent_hp = app.p2.hp


def observe_tutorial(app):
  t = getattr(app, "tutorial", None)
  if t is None or t.mode != "active":
    return
  kind, character = LESSONS[t.index]
  p, ball = app.p1, app.ball
  # Guided variants use measured in-game effects, not merely key presses.
  if t.course and kind == "match":
    done = determine_winner(p, app.p2) == 1
  elif t.course and kind == "main" and character == "Haste" and t.variant == 0:
    if t.phase == 0 and p.haste_rift is not None:
      t.phase = 1
    if t.phase == 1 and p.haste_rift is not None and math.hypot(p.x-p.haste_rift[0], p.y-p.haste_rift[1]) >= 60:
      t.phase = 2
    done = t.phase == 2 and p.haste_warp_trail is not None
  elif t.course and kind == "main" and character == "Haste":
    if t.phase == 0 and p.haste_rift is not None:
      t.phase = 1
      # Set up a distant serve along the actual rift's height. Once the
      # recast is ready the ball travels freely, even before the second press.
      ball.x = app.geometry.field_right - 120
      ball.y = p.haste_rift[1]
      ball.vx, ball.vy = -ball.normal_speed, 0.0
    if t.phase == 1 and p.haste_rift is not None and math.hypot(p.x-p.haste_rift[0], p.y-p.haste_rift[1]) >= 60:
      t.phase = 2
    if t.phase == 2 and p.haste_rift is None and p.haste_slash is not None:
      t.phase = 3
    if t.phase == 3 and ball.haste_boost > 0 and ball.last_touch_pid == p.pid and ball.vx > 0:
      t.phase = 4
      t.target_hp = app.p2.hp
    # Do not freeze the slash contact; let its shot reach the actual enemy
    # castle. Only then hold the damage popup and reduced HP for inspection.
    done = (t.phase == 4 and app.p2.hp < t.target_hp
            and ball.castle_damage_cooldowns[app.p2.pid] > 0)
  elif t.course and kind == "main" and character == "Drinker" and t.variant:
    if p.is_broken:
      t.phase = 1
    done = t.phase == 1 and not p.is_broken and p.alcohol == 0
  elif t.course and kind == "main" and character == "Shrine Maiden":
    if t.variant == 0:
      done = p.miko_timers[0] > 0
    elif t.variant == 1:
      if p.miko_timers[1] > 0:
        t.phase = 1
      done = t.phase == 1 and p.hp < t.initial_hp
    else:
      done = p.miko_timers[2] > 0 and p.hp > t.initial_hp + 1
  elif t.course and kind == "main" and character == "Grim Reaper":
    done = p.blood_points > t.initial_blood if t.variant else p.grim_active
  elif t.course and kind == "sub" and character == "Grim Reaper":
    if p.grim_sub_timer > 0:
      t.phase = 1
    done = t.phase == 1 and p.hp > t.last_hp and app.p2.hp < t.target_hp
  elif t.course and character == "Poisoner":
    if ball.poison_pending[app.p2.side] and (kind != "main" or t.variant or p.poison_main_timer > 0):
      if not t.phase:
        t.target_hp = app.p2.hp
        t.poison_due = min(ball.poison_pending[app.p2.side])
      t.phase = 1
    done = (t.phase == 1 and ball.elapsed >= t.poison_due
            and t.poison_due not in ball.poison_pending[app.p2.side]
            and app.p2.hp < t.target_hp and (not t.variant or p.poison_passive_cd > 0))
  elif t.course and character == "Power":
    if (p.power_timer if kind == "main" else p.basic_power_timer) > 0:
      t.phase = 1
    if kind == "main" and not t.variant:
      done = t.phase == 1 and p.power_timer > 0 and app.p2.stamina < t.initial_enemy_st
    else:
      done = t.phase == 1 and (p.power_timer if kind == "main" else p.basic_power_timer) > 0 and app.p2.hp < t.target_hp
  elif t.course and kind == "main" and character == "Booom":
    if ball.booom_owner == p.pid:
      t.phase = 1
      # Pause a real travelling shot in blast range, before physical contact.
      # The card's existing recast delay continues to count down.
      if not t.serve_gate and not ball.booom_remote_requested:
        target = (app.geometry.field_right - 95 if t.variant else app.p2.x - 57)
        if ball.x >= target and ball.vx > 0:
          t.serve_gate = "detonate"
    if t.variant:
      done = t.phase == 1 and ball.booom_blast is not None and app.p2.hp < t.target_hp
    else:
      done = t.phase == 1 and ball.booom_blast is not None and app.p2.booom_flinch_timer > 0
  elif t.course and kind == "sub" and character == "Booom":
    if app.p2.booom_debuff_timer > 0:
      t.phase = 1
    done = t.phase == 1 and app.p2.stamina < t.initial_enemy_st
  elif kind == "move":
    dx = p.x - t.start_position[0]
    dy = p.y - t.start_position[1]
    if t.phase == 0 and dy <= -70:
      t.phase = 1
    elif t.phase == 1 and dy >= 70:
      t.phase = 2
    done = t.phase == 2 and dx >= 100
  elif kind == "hit":
    done = ball.last_touch_pid == p.pid and ball.hit_count > 0
  elif kind == "defend":
    done = ball.castle_damage_cooldowns[p.pid] > 0 and p.hp < t.initial_hp
  elif kind == "lose":
    done = determine_winner(p, app.p2) == 2
  elif kind == "goal":
    done = ball.last_touch_pid == p.pid and determine_winner(p, app.p2) == 1
  elif kind == "stamina":
    done = ball.last_touch_pid == p.pid and p.sp > 0 and p.stamina < t.initial_stamina
  elif kind == "break":
    if t.phase == 0 and p.is_broken:
      t.phase = 1
    done = t.phase == 1 and not p.is_broken and p.stamina >= p.max_stamina
  elif kind == "sp":
    done = p.sp >= MAX_SP and ball.last_touch_pid == p.pid
  elif kind == "smash":
    if t.phase == 0 and ball.last_touch_pid == p.pid:
      t.phase = 1
      if t.course:
        t.serve_gate = "smash"
    if t.phase == 1 and ball.smash_owner == p.pid:
      t.phase = 2
      t.target_hp = app.p2.hp
    done = t.phase == 2 and app.p2.hp < t.target_hp
    if t.phase == 2 and not done and ball.smash_owner != p.pid:
      t.phase = 1
      p.sp = MAX_SP
      t.feedback, t.attempt_elapsed = "retry", 0.0
  elif kind == "subs":
    if t.phase == 0 and p.basic_uses[0] < t.initial_sub_uses:
      t.phase = 1
    done = t.phase == 1 and p.dash_timer > 0
  elif kind == "match":
    if app.p2.hp < t.last_opponent_hp - 0.1:
      t.phase += 1
      t.last_opponent_hp = app.p2.hp
    done = t.phase >= 2
  elif kind == "sub":
    if character == "Poisoner":
      if p.basic_uses[0]<t.initial_sub_uses:
        t.phase=1
      done=t.phase==1 and bool(ball.poison_pending[app.p2.side])
    elif character == "Grim Reaper":
      done = p.basic_uses[0] < t.initial_sub_uses
    elif character == "Power":
      if t.phase == 0 and p.basic_power_timer > 0:
        t.phase = 1
        t.activation_hits = ball.hit_count
      done = t.phase == 1 and p.basic_power_timer > 0 and ball.last_touch_pid == p.pid and ball.hit_count > t.activation_hits
    elif character == "Haste":
      if t.phase == 0 and p.haste_mag_timer > 0:
        t.phase = 1
      if t.course and t.phase == 1 and ball.last_touch_pid == p.pid and ball.smash_owner != p.pid:
        t.serve_gate = "smash"
      if t.phase == 1 and p.haste_mag_timer > 0 and ball.smash_owner == p.pid:
        t.phase = 2
        t.target_hp = app.p2.hp
      done = t.phase == 2 and app.p2.hp < t.target_hp
      if t.phase == 2 and not done and ball.smash_owner != p.pid:
        t.phase = 0
        p.sp = MAX_SP
        t.feedback, t.attempt_elapsed = "retry", 0.0
    elif character == "Rainbless":
      if t.phase == 0 and p.hp > t.last_hp and p.shield_amount > 0 and p.slot_cooldowns[0] > 0:
        t.phase = 1
        t.last_shield = p.shield_amount
      done = (t.phase == 1 and ball.castle_damage_cooldowns[p.pid] > 0
              and t.last_shield > p.shield_amount + 0.01)
      if done:
        t.absorbed = t.last_shield - p.shield_amount
    elif character in ("Giant", "Drinker"):
      done = p.stamina > t.last_stamina + (8 if character == "Giant" else 5) and p.slot_cooldowns[0] > 0
    elif character == "Shrine Maiden":
      done = any(timer > 0 for timer in p.miko_timers)
    elif character == "Speed":
      if t.phase == 0 and p.dash_timer > 0:
        t.phase = 1
        t.activation_hits = ball.hit_count
        t.dash_window = 1.0
      done = t.phase == 1 and t.dash_window > 0 and ball.last_touch_pid == p.pid and ball.hit_count > t.activation_hits
    else:
      done = p.slot_cooldowns[0] > 0 and app.p2.booom_debuff_timer > 0
  elif character == "Poisoner":
    done=p.poison_main_timer>0 and bool(ball.poison_clouds)
  elif character == "Grim Reaper":
    done = p.grim_active and p.blood_points > 0
  elif character == "Haste":
    if t.phase == 0 and p.haste_rift is not None:
      t.phase = 1
    if t.phase == 1 and p.haste_rift is not None and math.hypot(p.x - p.haste_rift[0], p.y - p.haste_rift[1]) >= 60:
      t.phase = 2
    if t.phase == 2 and p.haste_rift is None and p.haste_slash is not None:
      t.phase = 3
    done = t.phase == 3 and ball.haste_boost > 0 and ball.last_touch_pid == p.pid
  elif character == "Booom":
    if t.phase == 0 and ball.booom_owner == p.pid:
      t.phase = 1
      t.target_hp = app.p2.hp
    if t.phase == 1 and ball.booom_remote_requested:
      t.phase = 2
      t.target_hp = app.p2.hp
    done = (t.phase in (1, 2) and ball.booom_blast is not None
            and (app.p2.booom_flinch_timer > 0 or app.p2.hp < t.target_hp))
  elif character == "Drinker":
    if t.phase == 0 and p.alcohol > 0 and p.shield_amount > 0:
      t.phase = 1
      t.activation_hits = ball.hit_count
    done = t.phase == 1 and p.shield_amount > 0 and ball.last_touch_pid == p.pid and ball.hit_count > t.activation_hits
  elif character == "Rainbless":
    if t.phase == 0 and p.heal_timer > 0:
      t.phase = 1
      t.initial_hp = p.hp
    done = t.phase == 1 and p.heal_timer > 0 and p.hp >= t.initial_hp + 5
  elif character in ("Power", "Giant"):
    timer = p.power_timer if character == "Power" else p.giant_timer
    if t.phase == 0 and timer > 0:
      t.phase = 1
      t.activation_hits = ball.hit_count
    done = t.phase == 1 and timer > 0 and ball.last_touch_pid == p.pid and ball.hit_count > t.activation_hits
  elif character == "Speed":
    if t.phase == 0 and p.speed_timer > 0:
      t.start_position = (p.x, p.y)
      t.phase = 1
      t.activation_hits = ball.hit_count
    if t.phase == 1 and p.speed_timer > 0 and math.hypot(p.x - t.start_position[0], p.y - t.start_position[1]) >= (80 if t.course else 100):
      t.phase = 2
    done = t.phase == 2 and p.speed_timer > 0 and ball.last_touch_pid == p.pid and ball.hit_count > t.activation_hits
  else:
    done = p.slot_cooldowns[2] > 0
  if done:
    t.cleared_for = 0.001
    t.successes += 1
    t.success_waits_for_ball = (
        kind in ("hit", "defend", "lose", "goal", "stamina", "sp", "smash", "match")
        or (kind in ("main", "sub") and character in ("Power", "Speed", "Giant", "Haste", "Booom", "Drinker"))
    )
    t.success_wall_seen = _ball_at_wall(ball) or kind in ("defend", "lose", "goal", "smash", "match")
    t.success_ready = False
    t.mode = "success"
    if t.course:
      t.success_summary = course_result(app)


def _ball_at_wall(ball, dt=0.0):
  geom = ball.geometry
  # A bounce can happen in an early physics substep and move away again
  # before rendering; include the distance the ball travels in this frame.
  margin = ball.radius + 1.0 + math.hypot(ball.vx, ball.vy) * min(0.05, max(0.0, dt))
  return (ball.x <= geom.field_left + margin or ball.x >= geom.field_right - margin
          or ball.y <= geom.field_top + margin or ball.y >= geom.field_bottom - margin)


def advance_tutorial(app, assets, pygame_mod, dt):
  t = getattr(app, "tutorial", None)
  if t is None or t.mode not in ("active", "success"):
    return
  if t.mode == "success":
    t.cleared_for += dt
    if t.success_waits_for_ball and _ball_at_wall(app.ball, dt):
      t.success_wall_seen = True
    if t.course:
      # Short, readable success feedback. No mandatory wall wait or OK modal.
      if manual_result_review(t):
        t.success_ready = t.cleared_for >= 0.45
        return
      t.success_ready = t.cleared_for >= (2.0 if character_observation(t) else 1.5)
      if t.success_ready:
        next_course_step(app, assets, pygame_mod)
      return
    t.success_ready = (t.cleared_for >= 1.2 and
                       (not t.success_waits_for_ball or t.success_wall_seen or t.cleared_for >= 6.0))
    return
  t.serve_delay = max(0.0, t.serve_delay - dt)
  t.attempt_elapsed += dt
  waiting_haste = (t.course and LESSONS[t.index] == ("main", "Haste")
                   and (t.phase < 3 if not t.variant else t.serve_gate == "haste_ready"))
  waiting_observation = t.course and t.comparison_no_ball and (t.phase==0 or LESSONS[t.index][0]=="subs")
  if not t.serve_gate and not t.serve_delay and not waiting_haste and not waiting_observation:
    t.play_elapsed += dt
  t.dash_window = max(0.0, t.dash_window - dt)
  observe_tutorial(app)
  kind, character = LESSONS[t.index]
  if t.phase != t.tracked_phase:
    t.tracked_phase = t.phase
    t.phase_elapsed = 0.0
  else:
    t.phase_elapsed += dt
  if t.mode != "active":
    return
  retry = (
      (t.course and kind == "main" and character == "Haste" and t.phase == 1 and app.p1.haste_rift is None)
      or (kind == "main" and character == "Booom" and t.phase in (1, 2) and app.ball.booom_owner is None)
      or (kind == "main" and character == "Haste" and t.phase == 3 and app.p1.haste_slash is None)
      or (kind == "sub" and character == "Speed" and t.phase == 1 and t.dash_window <= 0)
      or (kind == "main" and character == "Drinker" and t.phase == 1 and app.p1.shield_amount <= 0)
      or (kind == "main" and character == "Rainbless" and t.phase == 1 and app.p1.heal_timer <= 0)
      or (kind == "sub" and character == "Rainbless" and t.phase == 1 and app.p1.shield_amount <= 0)
      or (kind == "sub" and character == "Haste" and t.phase == 1 and app.p1.haste_mag_timer <= 0)
      or (kind == "sub" and character == "Power" and t.phase == 1 and app.p1.basic_power_timer <= 0)
  )
  if kind == "main" and character in ("Power", "Speed", "Giant") and t.phase >= 1:
    timer = {"Power": app.p1.power_timer, "Speed": app.p1.speed_timer,
             "Giant": app.p1.giant_timer}[character]
    if timer <= 0:
      retry = True
  missed_serve = (t.course and kind in ("hit","goal","stamina","sp") and
                  app.ball.castle_damage_cooldowns[app.p1.pid] > 0)
  if haste_result_review(t):
    # An early recast or missed incoming ball should offer a useful retry
    # instead of silently letting an ordinary aura return count as success.
    if t.phase == 3 and app.p1.haste_slash is None:
      retry_course_step(app, assets, pygame_mod, "haste_early")
      return
    if t.phase == 2 and not t.serve_gate and app.p1.haste_rift is not None and (
        app.ball.x < app.p1.haste_rift[0] + 35 or app.ball.vx >= 0):
      retry_course_step(app, assets, pygame_mod, "haste_late")
      return
  if t.course and (missed_serve or retry or t.play_elapsed >= (75.0 if kind == "match" else 16.0)
                   or (kind != "lose" and app.p1.hp <= 0)
                   or (kind not in ("goal", "match") and app.p2.hp <= 0)):
    reason = "expired" if retry else "miss" if missed_serve or app.p1.hp <= 0 or app.p2.hp <= 0 else "timeout"
    retry_course_step(app, assets, pygame_mod, reason)
    return
  if retry:
    t.phase = 0
    t.feedback, t.attempt_elapsed = "retry", 0.0
    if kind == "sub" and character == "Rainbless":
      app.p1.hp = min(app.p1.hp, app.p1.max_hp - 30)
  t.last_hp, t.last_stamina, t.last_shield = app.p1.hp, app.p1.stamina, app.p1.shield_amount


def character_observation(tutorial):
  kind, character = LESSONS[tutorial.index]
  return kind in ("defend", "lose", "break") or character in ("Rainbless", "Drinker", "Shrine Maiden", "Grim Reaper", "Poisoner")


def retry_course_step(app, assets, pygame_mod, reason="manual"):
  t = app.tutorial
  t.retry_count += 1
  t.comparison_no_ball = False
  setup_attempt(app, assets, pygame_mod, feedback="retry")
  t.retry_reason = reason
  t.serve_delay = max(t.serve_delay, 1.4)


def course_allows_skill(tutorial, slot):
  if tutorial is None or not tutorial.course or tutorial.mode != "active":
    return True
  kind, character = LESSONS[tutorial.index]
  if kind == "match":
    return True
  if kind == "smash":
    return slot == 3
  if kind == "subs":
    return slot == tutorial.phase
  if character:
    if kind == "main" and character == "Haste":
      if tutorial.phase == 1 or tutorial.phase == 2 and tutorial.serve_gate == "haste_ready":
        return False  # Complete preparation before the incoming serve.
      if tutorial.phase >= 3:
        return False  # Observe the shot; don't place another rift.
    if kind == "main" and character in ("Grim Reaper", "Poisoner") and tutorial.variant:
      return False
    return slot == (2 if kind == "main" else 0) or (kind == "sub" and character == "Haste" and slot == 3)
  return False



def course_result(app):
  t,p,q,b = app.tutorial,app.p1,app.p2,app.ball
  kind,character=LESSONS[t.index]
  if kind=="move":
    return ("目印をすべて通過", "All markers reached")
  if kind=="hit":
    return ("返球できた！", "Ball returned!")
  if kind=="break":
    return (f"STが {p.stamina:.0f} まで回復", f"ST recovered to {p.stamina:.0f}")
  if kind=="sp":
    return (f"SP {p.sp:.0f}：スマッシュ準備完了", f"SP {p.sp:.0f}: smash ready")
  if kind=="stamina":
    return (f"ST {p.stamina:.0f} / SP {p.sp:.0f}", f"ST {p.stamina:.0f} / SP {p.sp:.0f}")
  if kind=="subs":
    return ("回復とダッシュを体験！", "Healing and dash practiced!")
  if character=="Haste" and kind=="main":
    if t.variant:
      damage = t.target_hp - q.hp
      return (f"敵城に命中！ HP {t.target_hp:.0f} → {q.hp:.0f}（-{damage:.0f}）",
              f"Castle hit! HP {t.target_hp:.0f} → {q.hp:.0f} (-{damage:.0f})")
    return ("裂け目に戻れた！", "Returned to the rift!")
  if character=="Speed":
    return ("高速移動で球に追いついた！", "Reached the ball with boosted movement!")
  if character=="Giant" and kind=="main":
    return (f"拡大したオーラで返球・ST {p.stamina:.0f}", f"Expanded aura returned the ball; ST {p.stamina:.0f}")
  if character=="Power" and kind=="main" and not t.variant or character=="Booom" and (kind=="sub" or not t.variant):
    return (f"相手 ST {q.stamina:.0f}", f"Enemy ST {q.stamina:.0f}")
  if character=="Giant" or character=="Drinker":
    return (f"HP {p.hp:.0f} / ST {p.stamina:.0f}", f"HP {p.hp:.0f} / ST {p.stamina:.0f}")
  if character=="Rainbless" and kind=="sub":
    return (f"シールドで {t.absorbed:.0f} ダメージを吸収！", f"Shield absorbed {t.absorbed:.0f} damage!")
  if character=="Booom" and kind=="main" and t.variant:
    return (f"爆風が敵城に命中！ HP {q.hp:.0f}", f"Blast hit the castle! HP {q.hp:.0f}")
  if character=="Poisoner":
    return (f"毒ダメージを確認！ 敵HP {q.hp:.0f}", f"Poison damage confirmed! Enemy HP {q.hp:.0f}")
  return (f"自分 HP {p.hp:.0f} / 相手 HP {q.hp:.0f}", f"Your HP {p.hp:.0f} / Enemy HP {q.hp:.0f}")
