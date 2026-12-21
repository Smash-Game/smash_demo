"""オンライン同期用のプレイヤー状態フィールド定義と直列化ヘルパー。"""

ONLINE_PLAYER_STATE_FIELDS = (
    "x", "y", "hp", "stamina", "break_timer", "hit_cooldown_timer",
    "power_timer", "speed_timer", "skill_cooldown", "slots", "deck",
    "sp", "sp_flash_timer", "base_speed", "attack_growth", "vx", "vy",
    "fixed_team", "slot_cooldowns", "basic_power_timer", "heal_timer",
    "giant_timer", "radius", "dash_timer", "dash_direction", "basic_uses", "shields",
    "haste_mag_timer", "haste_rift", "haste_slash", "haste_warp_trail",
    "max_hp", "corrosion_flash", "booom_stacks", "booom_flinch_timer",
    "alcohol", "drinker_bottles", "drinker_charge", "drinker_phase", "haste_smash_sealed",
    "miko_next", "miko_timers", "grim_active", "blood_points", "grim_sub_timer",
    "grim_main_timer", "grim_hp_bonus", "grim_smashes_remaining",
    "poison_main_timer", "poison_passive_cd", "poison_sub_timer",
)


def serialize_player_state(player) -> list:
  """Return ordered player state values matching ONLINE_PLAYER_STATE_FIELDS."""
  return [getattr(player, field) for field in ONLINE_PLAYER_STATE_FIELDS]
