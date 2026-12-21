"""オンライン同期用のボール状態フィールド定義と直列化ヘルパー。"""

ONLINE_BALL_STATE_FIELDS = (
    "x", "y", "vx", "vy", "elapsed", "hit_count", "smash_owner",
    "last_touch_pid", "curve_rate", "spin_elapsed", "speed_hit_credit",
    "smash_mag_bonus", "haste_boost", "haste_distance", "damage_popups",
    "zone_hold_time", "booom_owner", "booom_stacks", "booom_blast",
    "poison_clouds", "poison_until",
)


def serialize_ball_state(ball) -> dict:
  """Return a dictionary of ball state values for snapshot encoding."""
  return {field: getattr(ball, field) for field in ONLINE_BALL_STATE_FIELDS}
