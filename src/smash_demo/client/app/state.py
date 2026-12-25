"""クライアントアプリ全体の状態コンテナ（ClientAppState）と画面選択肢の純粋ヘルパー。"""
from collections import deque
from dataclasses import dataclass, field
import math
import random
import time
from typing import Any

from smash_demo.shared.rules import (
    CHARACTERS,
    DEFAULT_GEOMETRY,
    MAX_SMASH_STOCK,
    MatchGeometry,
    team_is_valid,
)

# The setup screen orders slots differently from the simulation's team data.
CPU_LEVEL_NAMES_JP = ("初心者向け", "やさしい", "ふつう", "強い", "ぼけなす")
CPU_LEVEL_NAMES_EN = ("Beginner", "Easy", "Normal", "Strong", "Bokenasu")


def cpu_level_label(level, use_jp=True, gap=" "):
  names = CPU_LEVEL_NAMES_JP if use_jp else CPU_LEVEL_NAMES_EN
  return f"Lv{level}{gap}{names[level - 1]}" if 1 <= level <= len(names) else f"Lv{level}"

RANDOM_PICK = "Random"
SETUP_CHOICES = (*CHARACTERS, RANDOM_PICK)
SETUP_ORDER = (2, 1, 0)
SETUP_DUPLICATE_MESSAGE_DURATION = 1.2
SETUP_DUPLICATE_SHAKE_DURATION = 0.6


def team_selection_valid(team) -> bool:
  """おまかせは複数枠に置けるが、具体的なキャラクターは重複不可。"""
  if len(team) != 3 or any(choice not in SETUP_CHOICES for choice in team):
    return False
  chosen = [choice for choice in team if choice != RANDOM_PICK]
  return len(chosen) == len(set(chosen))


def resolve_team(team):
  """試合開始時に、おまかせ枠だけを既指定枠と重ならないよう抽選する。"""
  if not team_selection_valid(team):
    raise ValueError('invalid team selection')
  pool = [character for character in CHARACTERS if character not in team]
  draws = iter(random.sample(pool, team.count(RANDOM_PICK)))
  return [next(draws) if choice == RANDOM_PICK else choice for choice in team]


def cycle_doubles_roles(assignments, index: int, direction: int) -> None:
  roles = ("CPU", "1P", "2P")
  old = assignments[index]
  choice = roles.index(old)
  for _ in roles:
    choice = (choice + direction) % len(roles)
    new = roles[choice]
    if old == "1P" and (new == "CPU" or new not in assignments):
      continue
    if new in ("1P", "2P") and new in assignments:
      other = assignments.index(new)
      assignments[other] = old
    assignments[index] = new
    return


def summarize_frame_times(samples):
  if len(samples) < 2:
    return None
  elapsed = samples[-1][0] - samples[0][0]
  if elapsed <= 0:
    return None
  frame_times = sorted(sample[1] for sample in list(samples)[1:])
  count = len(frame_times)
  return {
      "fps": count / elapsed,
      "average_ms": sum(frame_times) / count,
      "p95_ms": frame_times[max(0, math.ceil(count * 0.95) - 1)],
      "max_ms": frame_times[-1],
  }


def online_roster_has_matchup(roster) -> bool:
  roles = {member.get("room_role"): member.get("id") for member in roster}
  return isinstance(roles.get("1P"), int) and isinstance(roles.get("2P"), int)


def online_gameover_choices(is_owner: bool, roster, disconnected: bool, use_jp: bool):
  if disconnected:
    return (("leave", "ルームメニューに戻る" if use_jp else "Back to room menu"),)
  choices = []
  if is_owner and online_roster_has_matchup(roster):
    choices.append(("rematch", "再試合" if use_jp else "Rematch"))
  choices.append(("lobby", "ロビーに戻る" if use_jp else "Return to room lobby"))
  choices.append(("leave", "ルームを退出" if use_jp else "Leave room"))
  return tuple(choices)


def lobby_leave_choices(use_jp: bool):
  return (
      ("leave", "退出する" if use_jp else "Leave"),
      ("cancel", "キャンセル" if use_jp else "Cancel"),
  )


def menu_choices(app_state: "ClientAppState", use_jp: bool) -> tuple[str, ...]:
  stage = app_state.menu_stage
  if stage == "mode":
    return (
        ("レーティングモード", "固定スキルモード", "カードモード", "ダブルスモード", "チュートリアル", "ランキング", "マイページ")
        if use_jp
        else ("Rating mode", "Fixed skills", "Card mode", "Doubles", "Tutorial", "Ranking", "My page")
    )
  if stage == "opponent":
    local = "ローカルカスタムマッチ" if use_jp else "Local custom match"
    if app_state.fixed_mode and not app_state.doubles_mode:
      return (local, "オンライン対戦" if use_jp else "Online")
    return (local,)
  if stage == "local":
    if app_state.picker == "role":
      return ("1P", "2P", "CPU")
    if app_state.picker == "level":
      return tuple(cpu_level_label(i, use_jp) for i in range(1, 6 if app_state.fixed_mode and not app_state.doubles_mode else 5))
    seats = tuple(app_state.seat_label(i, use_jp) for i in range(len(app_state.levels)))
    if app_state.local_mode != "card":
      return seats + (("次へ　編成" if use_jp else "Next  /  Skills"),)
    if min(app_state.levels) > 0:
      return seats + (("観戦開始" if use_jp else "Watch match"),)
    return seats + (("試合開始" if use_jp else "Start match"),)
  if stage == "level":
    return tuple(cpu_level_label(i, use_jp, gap="  ")
                 for i in range(1, 6 if app_state.fixed_mode and not app_state.doubles_mode else 5))
  if stage == "cpu_team":
    return (
        ("おすすめ構成", "CPUカスタム")
        if use_jp
        else ("Recommended team", "Customize CPU")
    )
  return tuple(
      f"{('サブ1', 'サブ2', 'メイン')[i] if use_jp else ('Sub 1', 'Sub 2', 'Main')[i]}:  < {skill} >"
      for i, skill in enumerate(app_state.cpu_team)
  ) + (("決定" if use_jp else "Confirm"),)


def current_online_gameover_choices(app_state: "ClientAppState", use_jp: bool):
  client = app_state.online_client
  disconnected = (
      client is None
      or app_state.winner == "Server disconnected"
      or time.monotonic() - client.last_received > 5.0
  )
  roster = client.roster if client is not None else []
  is_owner = bool(client is not None and client.is_owner)
  return disconnected, online_gameover_choices(is_owner, roster, disconnected, use_jp)


@dataclass
class ClientAppState:
  server_address: str = "127.0.0.1:8765"
  online_mode: bool = False
  state: str = "username"
  geometry: MatchGeometry = DEFAULT_GEOMETRY

  p2_is_cpu: bool = True
  fixed_mode: bool = False
  doubles_mode: bool = False
  doubles_assignments: list[str] = field(
      default_factory=lambda: ["1P", "CPU", "2P", "CPU"]
  )
  doubles_cpu_teams: list[list[str]] = field(
      default_factory=lambda: [random.sample(CHARACTERS, 3) for _ in range(4)]
  )
  doubles_cursor: int = 0
  extra_players: list[Any] = field(default_factory=list)

  online_client: Any = None
  online_message: str = ""
  room_action: str = "create"
  room_code: str = ""
  room_menu_selection: int = 0
  lobby_cursor: int = 0
  lobby_leave_confirm: bool = False
  lobby_leave_selection: int = 1
  player_name: str = ""
  player_name_error: str = ""
  mastery_store: Any = None
  rating_mode: bool = False
  rating_match_id: str | None = None
  rating_result: Any = None
  rating_won: bool | None = None
  rating_result_at: float = 0.0
  rating_anim_seconds: float = 0.0
  rating_error: str = ""
  rating_active_time: float = 0.0
  rating_idle_time: float = 0.0
  rating_input_edge: bool = False
  rating_had_damage: bool = False
  rating_last_hp: float = 0.0
  rating_last_broken: bool = False
  rating_breaks: int = 0
  replay_recorder: Any = None
  casual_replay_header: Any = None
  casual_replay_result_id: str | None = None
  replay_playback: Any = None
  replay_edges: list = field(default_factory=lambda: [[], []])
  replay_cleanup_done: bool = False
  thumbnail_pending: str | None = None
  mypage_tab: int = 0
  mypage_selection: int = 0
  mypage_cache: Any = None
  mypage_delete_pending: str = ""
  selected_replays: set = field(default_factory=set)
  profile_import_pending: Any = None
  mypage_detail: Any = None
  mypage_search: str = ""
  mypage_searching: bool = False
  mypage_sort: int = 0
  history_sort: int = 0
  history_filter: int = 0
  history_offset: int = 0
  mypage_statistics: Any = None
  statistics_graph: int = 0
  clip_edit_field: str = ""
  clip_edit_text: str = ""
  clip_edit_id: str = ""
  ime_text: str = ""
  text_input_active: bool = False
  online_stock_limit: int = MAX_SMASH_STOCK
  online_rematch_pending: bool = False
  online_returned_to_lobby: bool = False
  online_gameover_entered_at: float = 0.0

  teams: list[list[str]] = field(
      default_factory=lambda: [
          ["Power", "Rainbless", "Speed"],
          ["Power", "Rainbless", "Giant"],
      ]
  )
  cpu_team: list[str] = field(default_factory=lambda: random.sample(CHARACTERS, 3))
  cpu_level: int = 3
  rating_levels: list[int] = field(default_factory=lambda: [0, 3])
  rating_teams: list[list[str]] = field(default_factory=lambda: [
      ["Power", "Rainbless", "Speed"], [RANDOM_PICK, RANDOM_PICK, RANDOM_PICK],
  ])
  menu_stage: str = "mode"
  menu_cursor: int = 0
  ranking: Any = None
  # 0 = 1P, -1 = 2P. Positive values are the independent CPU levels.
  local_levels: dict = field(default_factory=lambda: {
      "fixed": [0, 3], "card": [0, 3], "doubles": [0, 3, -1, 3],
  })
  local_teams: dict = field(default_factory=lambda: {
      "fixed": [["Power", "Rainbless", "Speed"], random.sample(CHARACTERS, 3)],
      "doubles": [random.sample(CHARACTERS, 3) for _ in range(4)],
  })
  picker: str = ""
  picker_seat: int = 0
  setup_page: int = 0
  pending_teams: list = field(default_factory=list)
  setup_player: int = 0
  setup_slot: int = 0
  setup_slots: list[int] = field(default_factory=lambda: [0, 0])
  setup_modes: list[str] = field(default_factory=lambda: ["top", "top"])
  setup_grid: list[int] = field(default_factory=lambda: [0, 0])
  setup_picks: list[list[str]] = field(default_factory=lambda: [[], []])
  setup_error_until: list[float] = field(default_factory=lambda: [0.0, 0.0])
  setup_ready: list[bool] = field(default_factory=lambda: [False, False])
  show_help_in_game: bool = False
  match_elapsed: float = 0.0
  draw_positions: list | None = None
  tutorial: Any = None

  p1: Any = None
  p2: Any = None
  ball: Any = None
  winner: str | None = None
  gameover_selection: int = 0
  pause_selection: int = 0
  options_selection: int = 0
  options_return: str = "title"
  menu_owner: Any = None
  pairing_return: str = "title"
  key_config: Any = None
  key_config_return: str = "options"

  running: bool = True
  frame_time_samples: deque = field(default_factory=lambda: deque(maxlen=180))
  frame_metrics: dict | None = None
  next_frame_metrics_update: float = 0.0
  online_stock_limit_default: int = 1

  @property
  def local_mode(self):
    return "doubles" if self.doubles_mode else "fixed" if self.fixed_mode else "card"

  @property
  def levels(self):
    return self.rating_levels if self.rating_mode else self.local_levels[self.local_mode]

  @property
  def custom_teams(self):
    return self.rating_teams if self.rating_mode else self.local_teams[self.local_mode]

  @property
  def custom_match(self):
    return self.menu_stage == "local" and not self.online_mode and self.tutorial is None

  def control_for(self, seat):
    return None if self.levels[seat] > 0 else 1 - self.levels[seat]

  def seat_label(self, seat, use_jp=True):
    level = self.levels[seat]
    if level <= 0:
      return f"{self.control_for(seat)}P"
    return f"CPU {cpu_level_label(level, use_jp)}"

  def panel_seat(self, panel):
    return self.setup_page + panel * (len(self.levels) // 2)

  def panel_owner(self, panel):
    # A single operator can edit both panels, including CPU vs CPU.
    if 0 not in self.levels or -1 not in self.levels:
      return 1
    return self.control_for(self.panel_seat(panel)) or 1

  def panel_for(self, operator):
    for panel in (self.setup_player, 1 - self.setup_player):
      if self.panel_owner(panel) == operator:
        return panel
    return None

  def selection_team(self, player):
    return self.teams[player]

  def team_valid(self, player_index: int) -> bool:
    return len(self.teams[player_index]) == 3 and team_is_valid(
        self.teams[player_index]
    )
