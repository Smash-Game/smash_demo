"""サーバー状態から MessagePack 送信用スナップショット辞書を組み立てるモジュール。"""
from smash_demo.shared.model import (
    ONLINE_PLAYER_STATE_FIELDS,
    serialize_ball_state,
    serialize_player_state,
)


def player_state(player):
  """Return ordered player state values matching ONLINE_PLAYER_STATE_FIELDS."""
  return serialize_player_state(player)


def ball_state(ball):
  """Return dictionary of ball state values."""
  return serialize_ball_state(ball)


class SnapshotManager:
  PLAYER_FLOAT_FIELDS = frozenset((
      "x", "y", "hp", "stamina", "break_timer", "hit_cooldown_timer",
      "power_timer", "speed_timer", "skill_cooldown", "sp", "sp_flash_timer",
      "base_speed", "vx", "vy", "basic_power_timer", "heal_timer",
      "giant_timer", "radius", "dash_timer", "haste_mag_timer", "max_hp",
      "corrosion_flash", "booom_flinch_timer",
      "alcohol", "drinker_charge", "drinker_phase", "blood_points", "grim_sub_timer",
      "grim_main_timer", "grim_hp_bonus", "poison_main_timer", "poison_passive_cd", "poison_sub_timer",
  ))

  @staticmethod
  def player_state(player, player_id):
    state = {field: getattr(player, field) for field in ONLINE_PLAYER_STATE_FIELDS}
    for field in SnapshotManager.PLAYER_FLOAT_FIELDS:
      state[field] = float(state[field])
    state["slot_cooldowns"] = [float(value) for value in state["slot_cooldowns"]]
    state["dash_direction"] = [float(value) for value in state["dash_direction"]]
    if state["haste_rift"] is not None:
      state["haste_rift"] = [float(value) for value in state["haste_rift"]]
    if state["haste_slash"] is not None:
      slash = state["haste_slash"]
      state["haste_slash"] = (
          [float(value) for value in slash[:3]] + list(slash[3:])
      )
    if state["haste_warp_trail"] is not None:
      state["haste_warp_trail"] = [
          float(value) for value in state["haste_warp_trail"]
      ]
    state["shields"] = [
        {
            "amount": float(shield["amount"]),
            "remaining": float(shield["remaining"]),
        }
        for shield in state["shields"]
    ]
    state["player_id"] = player_id
    state["side"] = "left" if player_id == 1 else "right"
    return state

  @staticmethod
  def payload(room, client, tick, ball_state_fn=ball_state):
    winner = room.get("winner_pid")
    ball = ball_state_fn(room["ball"])
    for field in (
        "x", "y", "vx", "vy", "elapsed", "curve_rate", "spin_elapsed",
        "speed_hit_credit", "smash_mag_bonus", "haste_boost", "haste_distance",
    ):
      ball[field] = float(ball[field])
    ball["zone_hold_time"] = [float(value) for value in ball["zone_hold_time"]]
    ball["damage_popups"] = [
        [float(value) for value in popup]
        for popup in ball["damage_popups"][-4:]
    ]
    if ball["booom_blast"] is not None:
      ball["booom_blast"] = [float(value) for value in ball["booom_blast"]]
    return {
        "match_id": room["match_id"],
        "server_tick": tick,
        "phase": room["phase"],
        "input_ack": max(0, client["last_seq"]),
        "skill_ack": client["ack"],
        "players": [
            SnapshotManager.player_state(player, player_id)
            for player_id, player in enumerate(room["players"], start=1)
        ],
        "ball": ball,
        "winner": winner,
    }
