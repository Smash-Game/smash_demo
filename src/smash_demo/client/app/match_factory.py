"""ローカル・オンライン試合で使うPlayerとBallの生成を担当する。"""

from smash_demo.client.input import KeyConfig
from smash_demo.client.app.state import resolve_team
from smash_demo.client.presentation.theme import GRAY
from smash_demo.shared.rules import (
    BALL_RADIUS,
    DOUBLES_LEVEL_GROWTH,
    DOUBLES_SCALE,
    MAX_HP,
    PLAYER_CORE_RADIUS,
    MatchGeometry,
)
from smash_demo.shared.simulation import Ball, Player
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
from smash_demo.shared.simulation.abilities.grim_reaper import bind_match


def create_match_entities(pygame_mod, app_state, assets) -> None:
  if app_state.key_config is None:
    app_state.key_config = KeyConfig(pygame_mod)
  is_local_doubles = app_state.doubles_mode and not app_state.online_mode
  geom = MatchGeometry.for_mode(is_local_doubles)
  app_state.geometry = geom
  app_state.match_elapsed = 0.0
  app_state.extra_players = []
  custom = app_state.custom_match
  if is_local_doubles:
    left_health, right_health = [MAX_HP], [MAX_HP]
    left_limit, right_limit = [MAX_HP], [MAX_HP]
    left_shields, right_shields = [], []
    seat_info = ((1, 1, 0.34), (3, 1, 0.66), (2, 2, 0.34), (4, 2, 0.66))
    double_players = []
    for seat, (pid, side, y_ratio) in enumerate(seat_info):
      role = app_state.doubles_assignments[seat]
      control = 1 if role == "1P" else 2 if role == "2P" else None
      if custom:
        control = app_state.control_for(seat)
      key_map = (
          {
              "up": pygame_mod.K_w,
              "down": pygame_mod.K_s,
              "left": pygame_mod.K_a,
              "right": pygame_mod.K_d,
          }
          if control != 2
          else {
              "up": pygame_mod.K_i,
              "down": pygame_mod.K_k,
              "left": pygame_mod.K_j,
              "right": pygame_mod.K_l,
          }
      )
      skill_keys = (
          (app_state.key_config.keyboard_skill_keys.copy() if control == 1 else
           [pygame_mod.K_1, pygame_mod.K_2, pygame_mod.K_3, pygame_mod.K_4])
          if control != 2
          else [pygame_mod.K_7, pygame_mod.K_8, pygame_mod.K_9, pygame_mod.K_0]
      )
      team = (
          app_state.teams[control - 1]
          if control
          else app_state.doubles_cpu_teams[seat]
      )
      if custom:
        team = app_state.custom_teams[seat].copy()
      if not app_state.online_mode:
        team = resolve_team(team)
      img = assets.p1_img if side == 1 else assets.p2_img
      if img:
        diameter = max(2, round(PLAYER_CORE_RADIUS * 2 * DOUBLES_SCALE))
        img = pygame_mod.transform.smoothscale(img, (diameter, diameter))
      player = Player(
          pid,
          geom.field_left + 130 if side == 1 else geom.field_right - 130,
          geom.field_top + geom.field_height * y_ratio,
          GRAY,
          key_map,
          skill_keys,
          img,
          is_cpu=control is None,
          fixed_team=team,
          side=side,
          scale=DOUBLES_SCALE,
          health=left_health if side == 1 else right_health,
          control_id=control,
          shields=left_shields if side == 1 else right_shields,
          health_limit=left_limit if side == 1 else right_limit,
          geometry=geom,
      )
      player.doubles = True
      player.cpu_level = max(1, app_state.levels[seat]) if custom else min(app_state.cpu_level, 4)
      double_players.append(player)
    double_players[0].teammate, double_players[1].teammate = (
        double_players[1],
        double_players[0],
    )
    double_players[2].teammate, double_players[3].teammate = (
        double_players[3],
        double_players[2],
    )
    for first, second in ((double_players[0], double_players[1]),
                          (double_players[2], double_players[3])):
      maximum = first.initial_max_hp + second.initial_max_hp
      first.initial_max_hp = second.initial_max_hp = maximum
      first.max_hp = first.hp = maximum
    app_state.p1, app_state.p2 = double_players[0], double_players[2]
    app_state.extra_players = [double_players[1], double_players[3]]
    diameter = max(2, round(BALL_RADIUS * 2 * DOUBLES_SCALE))
    scaled_ball = (
        pygame_mod.transform.smoothscale(assets.ball_img, (diameter, diameter))
        if assets.ball_img
        else None
    )
    scaled_smash = (
        pygame_mod.transform.smoothscale(assets.smash_ball_img, (diameter, diameter))
        if assets.smash_ball_img
        else None
    )
    app_state.ball = Ball(
        scaled_ball,
        scaled_smash,
        scale=DOUBLES_SCALE,
        level_growth=DOUBLES_LEVEL_GROWTH,
        geometry=geom,
    )
    bind_match(app_state.ball, double_players)
    return

  players = []
  for seat in range(2):
    pid = seat + 1
    if custom:
      level = max(0, app_state.levels[seat])
      control = app_state.control_for(seat)
      team = app_state.custom_teams[seat].copy() if app_state.fixed_mode else None
    else:
      cpu = seat == 1 and app_state.p2_is_cpu and not app_state.online_mode
      level = app_state.cpu_level if cpu else 0
      control = None if cpu else pid
      team = app_state.cpu_team if cpu else app_state.teams[seat]
      if not (app_state.fixed_mode or app_state.online_mode):
        team = None
    if team is not None and not app_state.online_mode:
      team = resolve_team(team)
    use_ex = (level in (1, 2, 3, 5) and app_state.fixed_mode and not app_state.online_mode
              and not app_state.doubles_mode and app_state.tutorial is None)
    cls = ExPlayer if use_ex else Player
    first = (control or pid) == 1
    keys = ((pygame_mod.K_w, pygame_mod.K_s, pygame_mod.K_a, pygame_mod.K_d)
            if first else (pygame_mod.K_i, pygame_mod.K_k, pygame_mod.K_j, pygame_mod.K_l))
    player = cls(
        pid, geom.field_left + 140 if seat == 0 else geom.field_right - 140,
        geom.center_y_int, GRAY, dict(zip(("up", "down", "left", "right"), keys)),
        app_state.key_config.keyboard_skill_keys.copy() if first else
        [pygame_mod.K_7, pygame_mod.K_8, pygame_mod.K_9, pygame_mod.K_0],
        assets.p1_img if seat == 0 else assets.p2_img,
        is_cpu=bool(level), fixed_team=team, geometry=geom,
        control_id=control if custom else None,
        **({"enemy": None, "level": level} if use_ex else {}),
    )
    if not use_ex:
      player.cpu_level = min(level or app_state.cpu_level, 4)
    players.append(player)
  p1, p2 = players
  for player, enemy in ((p1, p2), (p2, p1)):
    if isinstance(player, ExPlayer):
      player.enemy = enemy
  app_state.p1 = p1
  app_state.p2 = p2
  app_state.ball = Ball(assets.ball_img, assets.smash_ball_img, geometry=geom)
  bind_match(app_state.ball, (p1, p2))
