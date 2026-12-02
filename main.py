import asyncio
import os
import sys
import random
import math
import time
import pygame
from online_net import OnlineClient
try:
    from pygame._sdl2 import controller as game_controller
except ImportError:
    game_controller = None

# ==========================================
# ゲームバランス・パラメータ設定
# ==========================================
WIDTH, HEIGHT = 1200, 720
FPS = 60

# フィールド設定
FIELD_TOP = 110
FIELD_BOTTOM = HEIGHT - 130
BASE_HEIGHT = HEIGHT
BASE_FIELD_BOTTOM = FIELD_BOTTOM
DOUBLES_FIELD_BOTTOM = FIELD_TOP + round((BASE_FIELD_BOTTOM - FIELD_TOP) * 1.5)
DOUBLES_HEIGHT = DOUBLES_FIELD_BOTTOM + (BASE_HEIGHT - BASE_FIELD_BOTTOM)
FIELD_LEFT = 60
FIELD_RIGHT = WIDTH - 60
CENTER_X = WIDTH // 2
LEFT_MOVE_LIMIT = FIELD_LEFT + (FIELD_RIGHT - FIELD_LEFT) * 2 // 5
RIGHT_MOVE_LIMIT = FIELD_RIGHT - (FIELD_RIGHT - FIELD_LEFT) * 2 // 5

# ステータス初期値
MAX_HP = 120
BASE_ATK = 30
MAX_STAMINA = 50.0
MAX_SP = 50.0
MAX_SMASH_STOCK = 2
SP_READY_FLASH_DURATION = 0.5
STAMINA_REGEN_PER_SEC = 4.0
STAMINA_REGEN_DELAY = 1.0      # ボールから離れてから回復が始まるまでの秒数
STAMINA_COST_ON_HIT = 4.0      # ボール接触時の基本スタミナ減少量
SMASH_EXTRA_STAMINA_COST = 9.0  # 相手のスマッシュを受けたときの追加消費
AURA_STAMINA_COST_PER_SEC = 5.0  # オーラにボールが重なっている間の消費量
BREAK_DURATION = 3.0           # Breakの継続時間（秒）
BREAK_SPEED_MULTIPLIER = 0.1   # Break中の移動速度倍率

# 移動・ボール物理
PLAYER_RADIUS = 26
PLAYER_CORE_RADIUS = 15
PLAYER_CASTLE_CORE_GAP = 12.0
PLAYER_BASE_SPEED = 370.0
BALL_RADIUS = 32
CASTLE_DAMAGE_COOLDOWN = 0.2
BALL_BASE_SPEED = 290.0
BALL_SPEED_PER_SECOND = 0.4
BALL_SPEED_PER_HIT = 3.0
BALL_DEEP_HIT_BONUS = 0.5  # extra hit-growth credit at full aura penetration
MAX_BALL_SPEED = 560.0
PLAYER_SPEED_MARGIN = 80.0
PLAYER_SPEED_GROWTH_RATIO = 0.6
GIANT_OUTWARD_IMPULSE = 0.65
ATTACK_GROWTH_INTERVAL = 60.0
ATTACK_GROWTH_AMOUNT = 2
AURA_CONTACT_DELAY = 0.08
CURVE_FROM_RUBBING = 0.04
MIN_SPIN_RATE = 0.08  # weaker rubbing does not produce spin
SPIN_STAMINA_COST_PER_RATE = 2.0
SPIN_DELAY = 0.35  # straight travel after leaving the aura, before spin bends the ball
SPIN_RAMP_DURATION = 0.5  # seconds from spin onset to full strength
MIN_SPIN_TURN_RADIUS = (FIELD_BOTTOM - FIELD_TOP) * 0.6
HIT_COOLDOWN = 0.18
CONTROLLER_DEADZONE = 0.2
MOUSE_CONTROL_DISTANCE = 180.0
MOUSE_MAX_SPEED_MULTIPLIER = 1.0

# スキル設定
SKILL_COOLDOWN = 5.0
SMASH_COOLDOWN = 1.0
HEAL_AMOUNT = 40
POWER_ATK_BONUS = 20
POWER_DURATION = 4.0
POWER_EXTRA_STAMINA_DMG = 5.0  # power状態中の相手がボールに触れたときの追加スタミナ減少
SPEED_MULTIPLIER = 2.0         # speedスキル発動時の移動速度倍率
SPEED_DURATION = 4.0
DASH_DISTANCE = 135.0
DASH_DURATION = 0.18
DOUBLES_SCALE = 1.0  # Keep horizontal distances, object sizes and speeds at singles scale.
DOUBLES_LEVEL_GROWTH = 1.2
DOUBLES_STAMINA_MULTIPLIER = 1.5
BASIC_SKILL_USES = 2
BASIC_HEAL_AMOUNT = round(HEAL_AMOUNT / 2 * 2 / 3)
DOUBLES_BASIC_STAMINA_RECOVERY = MAX_STAMINA / 4 * 2 / 3
BASIC_HEAL_SHIELD_DURATION = 2.0
DOUBLES_DAMAGE_MULTIPLIER = 1.25

# 色定義
WHITE = (255, 255, 255)
BLACK = (20, 22, 30)
GRAY = (80, 85, 100)
DARK_GRAY = (40, 44, 55)
PANEL_BG = (28, 32, 44)
BLUE = (70, 150, 255)
RED = (255, 85, 85)
GREEN = (80, 220, 120)
YELLOW = (250, 210, 60)
CYAN = (70, 230, 230)

SKILL_COLORS = {
    "heal": GREEN,
    "power": RED,
    "speed": CYAN,
    "Smash Ball": YELLOW,
    "Power": RED,
    "Rainbless": GREEN,
    "Speed": CYAN,
    "Giant": (190, 145, 240),
}


def set_match_geometry(doubles):
    global HEIGHT, FIELD_BOTTOM
    HEIGHT = DOUBLES_HEIGHT if doubles else BASE_HEIGHT
    FIELD_BOTTOM = DOUBLES_FIELD_BOTTOM if doubles else BASE_FIELD_BOTTOM


CHARACTERS = ("Power", "Rainbless", "Speed", "Giant")
FIXED_COOLDOWNS = (8.0, 8.0, 14.0)


def load_image_or_none(filename, size):
    path = os.path.join("assets", filename)
    if os.path.exists(path):
        try:
            img = pygame.image.load(path).convert_alpha()
            return pygame.transform.smoothscale(img, size)
        except Exception as e:
            print(f"画像読み込み失敗 ({filename}): {e}")
    return None


def setup_fonts():
    """
    assets/font.ttf があれば最優先で使用（Web版での日本語表示用）。
    なければデスクトップOSの日本語フォントを探し、Web版で未配置なら英語フォールバックに切り替える。
    """
    custom_font = os.path.join("assets", "font.ttf")
    if os.path.exists(custom_font):
        return (
            pygame.font.Font(custom_font, 15),
            pygame.font.Font(custom_font, 21),
            pygame.font.Font(custom_font, 42),
            True,
        )

    if sys.platform != "emscripten":
        candidates = ["meiryo", "yugothic", "msgothic", "hiraginosans", "notosanscjkjp"]
        for name in candidates:
            path = pygame.font.match_font(name)
            if path:
                return (
                    pygame.font.Font(path, 15),
                    pygame.font.Font(path, 21),
                    pygame.font.Font(path, 42),
                    True,
                )

    return (
        pygame.font.SysFont(None, 20),
        pygame.font.SysFont(None, 26),
        pygame.font.SysFont(None, 52),
        False,
    )


class Player:
    def __init__(self, pid, x, y, color, key_map, skill_keys, img, is_cpu=False, fixed_team=None,
                 side=None, scale=1.0, health=None, control_id=None, shields=None):
        self.pid = pid
        self.side = side if side is not None else pid
        self.scale = scale
        self.control_id = control_id
        self.teammate = None
        self.doubles = False
        self.formation_front = False
        self.formation_timer = 0.0
        self.health = health if health is not None else [MAX_HP]
        self.shields = shields if shields is not None else []
        self.x = float(x)
        self.y = float(y)
        self.vx = 0.0
        self.vy = 0.0
        self.radius = max(1, round(PLAYER_RADIUS * scale))
        self.core_radius = max(1, round(PLAYER_CORE_RADIUS * scale))
        self.base_speed = PLAYER_BASE_SPEED * scale
        self.attack_growth = 0
        self.color = color
        self.key_map = key_map
        self.skill_keys = skill_keys
        self.img = img
        self.is_cpu = is_cpu
        self.fixed_team = tuple(fixed_team) if fixed_team else None
        self.slot_cooldowns = [0.0, 0.0, 0.0]
        self.basic_uses = [BASIC_SKILL_USES, BASIC_SKILL_USES]
        self.move_input = (0.0, 0.0)
        self.dash_timer = 0.0
        self.dash_direction = (0.0, 0.0)
        self.basic_power_timer = 0.0
        self.heal_timer = 0.0
        self.giant_timer = 0.0

        # ステータス
        self.hp = MAX_HP
        self.stamina = MAX_STAMINA
        self.stamina_regen_delay = 0.0
        self.break_timer = 0.0
        self.hit_cooldown_timer = 0.0

        # バフタイマー
        self.power_timer = 0.0
        self.speed_timer = 0.0

        # 4枚目は常にSPで発動するスマッシュ
        self.slots = list(self.fixed_team) + ["Smash Ball"] if self.fixed_team else ["heal", "power", "speed", "Smash Ball"]
        self.skill_cooldown = 0.0
        self.deck = []
        self.sp = 0.0
        self.sp_flash_timer = 0.0

        # CPU用思考タイマー
        self.cpu_skill_think_timer = 0.8

    @property
    def hp(self):
        return self.health[0]

    @hp.setter
    def hp(self, value):
        self.health[0] = value

    @property
    def shield_amount(self):
        return sum(shield["amount"] for shield in self.shields)

    def update_shields(self, dt):
        for shield in self.shields:
            shield["remaining"] -= dt
        self.shields[:] = [shield for shield in self.shields
                           if shield["remaining"] > 0 and shield["amount"] > 0]

    def absorb_damage(self, damage):
        for shield in self.shields:
            absorbed = min(damage, shield["amount"])
            shield["amount"] -= absorbed
            damage -= absorbed
            if damage <= 0:
                break
        self.shields[:] = [shield for shield in self.shields if shield["amount"] > 0]
        return damage

    def restore_hp(self, amount):
        self.hp = min(MAX_HP, self.hp + max(0.0, amount))
        overflow = max(0.0, self.hp + self.shield_amount - MAX_HP)
        if overflow:
            self.absorb_damage(overflow)

    def add_shield(self, amount, duration):
        capacity = max(0.0, MAX_HP - self.hp - self.shield_amount)
        amount = min(max(0.0, amount), capacity)
        if amount > 0:
            self.shields.append({"amount": amount, "remaining": duration})

    @property
    def is_broken(self):
        return self.break_timer > 0

    @property
    def current_atk(self):
        atk = BASE_ATK + self.attack_growth
        if self.power_timer > 0:
            atk += POWER_ATK_BONUS
        if self.basic_power_timer > 0:
            atk += 10
        return atk

    @property
    def current_speed(self):
        spd = self.base_speed
        if self.is_broken:
            spd *= BREAK_SPEED_MULTIPLIER
        elif self.speed_timer > 0:
            spd *= SPEED_MULTIPLIER
        return spd

    def has_basic_uses(self, slot_idx):
        return self.slots[slot_idx] == "Speed" or self.basic_uses[slot_idx] > 0

    def basic_uses_label(self, slot_idx):
        return "∞" if self.slots[slot_idx] == "Speed" else str(self.basic_uses[slot_idx])

    def update(self, dt, keys, ball, stick=(0.0, 0.0), move_override=None):
        old_x, old_y = self.x, self.y
        if not self.doubles:
            self.update_shields(dt)
        if self.hit_cooldown_timer > 0:
            self.hit_cooldown_timer = max(0.0, self.hit_cooldown_timer - dt)
        if self.power_timer > 0:
            self.power_timer = max(0.0, self.power_timer - dt)
        if self.speed_timer > 0:
            self.speed_timer = max(0.0, self.speed_timer - dt)
        self.basic_power_timer = max(0.0, self.basic_power_timer - dt)
        self.giant_timer = max(0.0, self.giant_timer - dt)
        self.radius = max(1, round(PLAYER_RADIUS * self.scale * (3 if self.giant_timer > 0 else 1)))
        if self.heal_timer > 0:
            heal_dt = min(dt, self.heal_timer)
            self.restore_hp(HEAL_AMOUNT * heal_dt / 5.0)
            self.heal_timer = max(0.0, self.heal_timer - dt)
        self.slot_cooldowns = [max(0.0, cd - dt) for cd in self.slot_cooldowns]
        if self.skill_cooldown > 0:
            self.skill_cooldown = max(0.0, self.skill_cooldown - dt)
        if self.sp_flash_timer > 0:
            self.sp_flash_timer = max(0.0, self.sp_flash_timer - dt)

        if self.is_cpu:
            if self.doubles:
                self._update_doubles_formation(dt, ball)
            self._cpu_update_skills(dt, ball)

        regen_dt = dt if self.giant_timer > 0 else max(0.0, dt - self.stamina_regen_delay)
        self.stamina_regen_delay = max(0.0, self.stamina_regen_delay - dt)
        if self.is_broken:
            self.break_timer -= dt
            if self.break_timer <= 0:
                self.break_timer = 0.0
                self.stamina = MAX_STAMINA
        else:
            if self.stamina < MAX_STAMINA:
                self.stamina = min(MAX_STAMINA, self.stamina + STAMINA_REGEN_PER_SEC * regen_dt)

        if self.is_cpu:
            dx, dy = self._cpu_get_move(ball)
        elif move_override is not None:
            dx, dy = move_override
        else:
            dx, dy = 0.0, 0.0
            if keys[self.key_map["up"]]:
                dy -= 1.0
            if keys[self.key_map["down"]]:
                dy += 1.0
            if keys[self.key_map["left"]]:
                dx -= 1.0
            if keys[self.key_map["right"]]:
                dx += 1.0
            dx += stick[0]
            dy += stick[1]

        self.move_input = (dx, dy)

        if self.is_broken:
            self.dash_timer = 0.0
        dash_dt = min(dt, self.dash_timer)
        if dash_dt > 0:
            self.x += self.dash_direction[0] * DASH_DISTANCE * self.scale / DASH_DURATION * dash_dt
            self.y += self.dash_direction[1] * DASH_DISTANCE * self.scale / DASH_DURATION * dash_dt
            self.dash_timer = max(0.0, self.dash_timer - dash_dt)

        if dash_dt == 0 and (dx != 0 or dy != 0):
            length = math.hypot(dx, dy)
            max_length = MOUSE_MAX_SPEED_MULTIPLIER if move_override is not None else 1.0
            if length > max_length:
                dx *= max_length / length
                dy *= max_length / length
            self.x += dx * self.current_speed * dt
            self.y += dy * self.current_speed * dt

        base_radius = PLAYER_RADIUS * self.scale
        self.y = max(FIELD_TOP + base_radius, min(FIELD_BOTTOM - base_radius, self.y))
        if self.side == 1:
            self.x = max(FIELD_LEFT + self.core_radius + PLAYER_CASTLE_CORE_GAP * self.scale, min(LEFT_MOVE_LIMIT - self.core_radius, self.x))
        else:
            self.x = max(RIGHT_MOVE_LIMIT + self.core_radius, min(FIELD_RIGHT - self.core_radius - PLAYER_CASTLE_CORE_GAP * self.scale, self.x))
        self.vx = (self.x - old_x) / dt if dt else 0.0
        self.vy = (self.y - old_y) / dt if dt else 0.0

    def _cpu_get_move(self, ball):
        if self.doubles:
            return self._doubles_cpu_move(ball)
        right_limit = FIELD_RIGHT - self.core_radius - PLAYER_CASTLE_CORE_GAP * self.scale
        home_x = FIELD_RIGHT - 90
        center_y = (FIELD_TOP + FIELD_BOTTOM) / 2

        if ball.x >= self.x - 10:
            target_x = right_limit
            safe_dist = self.radius + ball.radius + 28
            if abs(ball.y - self.y) < safe_dist:
                if ball.y < center_y:
                    target_y = ball.y + safe_dist
                else:
                    target_y = ball.y - safe_dist
            else:
                target_y = self.y
        elif ball.vx > 0 or ball.x > CENTER_X:
            target_y = ball.y
            if ball.x > CENTER_X + 60 and ball.x < self.x - 15:
                target_x = max(CENTER_X + 80, ball.x + 15)
            else:
                target_x = home_x
        else:
            target_x = home_x
            target_y = center_y + (ball.y - center_y) * 0.4

        dx = target_x - self.x
        dy = target_y - self.y
        if abs(dx) < 8:
            dx = 0.0
        if abs(dy) < 8:
            dy = 0.0
        return dx, dy

    def _formation_score(self, ball):
        stamina = self.stamina / MAX_STAMINA
        score = stamina * 1.5 - (3.0 if self.is_broken else 0.0)
        score += 0.25 if self.sp >= MAX_SP else 0.0
        score += sum(cd <= 0 and (index == 2 or self.has_basic_uses(index))
                     for index, cd in enumerate(self.slot_cooldowns)) / 3 * 0.25
        if self.fixed_team:
            preferences = {"Power": 0.2, "Speed": 0.16, "Giant": 0.2, "Rainbless": -0.15}
            for index, skill in enumerate(self.fixed_team):
                readiness = (0.0 if index < 2 and not self.has_basic_uses(index) else
                             1.0 if self.slot_cooldowns[index] <= 0 else 0.3)
                score += preferences.get(skill, 0) * readiness * (1.0 if index == 2 else 0.4)
            if self.hp < MAX_HP * 0.5 and "Rainbless" in self.fixed_team:
                score -= 0.15
        own_front = self.x if self.side == 1 else WIDTH - self.x
        score += (own_front - FIELD_LEFT) / (CENTER_X - FIELD_LEFT) * 0.3
        score -= abs(self.y - ball.y) / (FIELD_BOTTOM - FIELD_TOP) * 0.2
        if self.hp < MAX_HP * 0.3:
            score -= 0.1 * (1.0 - stamina)
        return score

    def _update_doubles_formation(self, dt, ball):
        self.formation_timer -= dt
        if self.formation_timer > 0 or self.teammate is None:
            return
        self.formation_timer = 0.8
        own_score = self._formation_score(ball)
        teammate_score = self.teammate._formation_score(ball)
        self.formation_front = (own_score, -self.pid) > (teammate_score, -self.teammate.pid)
        if not self.teammate.is_cpu and not self.teammate.is_broken:
            teammate_depth = self.teammate.x - FIELD_LEFT if self.side == 1 else FIELD_RIGHT - self.teammate.x
            half_width = (LEFT_MOVE_LIMIT - FIELD_LEFT) if self.side == 1 else (FIELD_RIGHT - RIGHT_MOVE_LIMIT)
            if teammate_depth > half_width * 0.6:
                self.formation_front = False
            elif teammate_depth < half_width * 0.3 and self.stamina > MAX_STAMINA * 0.3:
                self.formation_front = True

    def _doubles_cpu_move(self, ball):
        teammate = self.teammate
        toward_own_side = ball.vx < 0 if self.side == 1 else ball.vx > 0
        target_x = (LEFT_MOVE_LIMIT - 65 if self.formation_front else FIELD_LEFT + 95) if self.side == 1 else (RIGHT_MOVE_LIMIT + 65 if self.formation_front else FIELD_RIGHT - 95)
        if teammate is not None:
            teammate_is_front = teammate.x > self.x if self.side == 1 else teammate.x < self.x
            if not self.formation_front and not teammate_is_front:
                target_x = FIELD_LEFT + 85 if self.side == 1 else FIELD_RIGHT - 85
        own_depth = ball.x - FIELD_LEFT if self.side == 1 else FIELD_RIGHT - ball.x
        own_width = LEFT_MOVE_LIMIT - FIELD_LEFT if self.side == 1 else FIELD_RIGHT - RIGHT_MOVE_LIMIT
        if toward_own_side and own_depth < own_width * 0.55 and not self.is_broken:
            my_distance = math.hypot(ball.x - self.x, ball.y - self.y)
            teammate_distance = math.hypot(ball.x - teammate.x, ball.y - teammate.y) if teammate else float("inf")
            if my_distance <= teammate_distance or (teammate and teammate.is_broken):
                clearance = self.radius + ball.radius + 8
                target_x = ball.x - clearance if self.side == 1 else ball.x + clearance
                target_x = max(FIELD_LEFT + 60, min(LEFT_MOVE_LIMIT - self.core_radius, target_x)) if self.side == 1 else max(RIGHT_MOVE_LIMIT + self.core_radius, min(FIELD_RIGHT - 60, target_x))
        if toward_own_side and abs(ball.vx) > 1:
            travel = max(0.0, min(1.2, (target_x - ball.x) / ball.vx))
            height = FIELD_BOTTOM - FIELD_TOP
            projected = (ball.y - FIELD_TOP + ball.vy * travel) % (2 * height)
            target_y = FIELD_TOP + (projected if projected <= height else 2 * height - projected)
        else:
            target_y = (FIELD_TOP + FIELD_BOTTOM) / 2 + (ball.y - (FIELD_TOP + FIELD_BOTTOM) / 2) * (0.65 if self.formation_front else 0.35)
        if teammate is not None and abs(target_y - teammate.y) < 55:
            target_y += 45 if teammate.y < (FIELD_TOP + FIELD_BOTTOM) / 2 else -45
        target_y = max(FIELD_TOP + 35, min(FIELD_BOTTOM - 35, target_y))
        dx, dy = target_x - self.x, target_y - self.y
        return (0.0 if abs(dx) < 10 else dx, 0.0 if abs(dy) < 10 else dy)

    def _cpu_update_skills(self, dt, ball):
        if self.doubles:
            self._doubles_cpu_skills(dt, ball)
            return
        if not self.is_broken and self.sp >= MAX_SP and self.sp_flash_timer <= 0 and not ball.is_smashed:
            self.use_skill(3, ball)
            return

        if self.fixed_team:
            self.cpu_skill_think_timer -= dt
            if self.cpu_skill_think_timer <= 0 and not self.is_broken:
                self.cpu_skill_think_timer = random.uniform(0.5, 1.0)
                available = [i for i in range(3) if self.slot_cooldowns[i] <= 0
                             and (i == 2 or self.has_basic_uses(i))]
                if available:
                    self.use_skill(random.choice(available), ball)
            return

        if self.skill_cooldown > 0:
            return

        self.cpu_skill_think_timer -= dt
        if self.cpu_skill_think_timer > 0:
            return
        self.cpu_skill_think_timer = random.uniform(0.35, 0.75)

        if self.is_broken:
            for i, sk in enumerate(self.slots):
                if sk == "speed":
                    self.use_skill(i, ball)
                    return
            return

        if self.hp <= MAX_HP - HEAL_AMOUNT:
            for i, sk in enumerate(self.slots):
                if sk == "heal":
                    self.use_skill(i, ball)
                    return

        valid_indices = [i for i, sk in enumerate(self.slots[:3]) if sk is not None]
        if valid_indices:
            self.use_skill(random.choice(valid_indices), ball)

    def _doubles_cpu_skills(self, dt, ball):
        self.cpu_skill_think_timer -= dt
        if self.cpu_skill_think_timer > 0 or self.is_broken:
            return
        self.cpu_skill_think_timer = random.uniform(0.45, 0.85)
        distance = math.hypot(ball.x - self.x, ball.y - self.y)
        threat = distance < 190 * self.scale
        choices = []
        hp_missing = MAX_HP - self.hp
        stamina_ratio = self.stamina / MAX_STAMINA
        own_half = ball.x < CENTER_X if self.side == 1 else ball.x > CENTER_X
        toward_castle = ball.vx < 0 if self.side == 1 else ball.vx > 0
        danger = threat and own_half and toward_castle
        if self.sp >= MAX_SP and not ball.is_smashed and threat:
            choices.append((8.0 if danger else 5.5, 3))
        for index, skill in enumerate(self.slots[:3]):
            if self.slot_cooldowns[index] > 0 or (index < 2 and not self.has_basic_uses(index)):
                continue
            if skill == "Rainbless" and self.hp <= MAX_HP - (BASIC_HEAL_AMOUNT if index < 2 else 25):
                priority = 5.0 + hp_missing / MAX_HP * 5.0 + (0.5 if index == 2 else 0.0)
                if index == 2 and self.heal_timer > 0:
                    continue
                choices.append((priority, index))
            elif skill == "Giant" and ((index < 2 and self.stamina < MAX_STAMINA * 0.55) or (index == 2 and threat)):
                priority = (6.0 + (1.0 - stamina_ratio) * 4.0) if index < 2 else (7.5 if danger else 4.0)
                choices.append((priority, index))
            elif skill == "Power" and threat and self.formation_front:
                choices.append((5.0 + (1.0 if index == 2 else 0.0), index))
            elif skill == "Speed" and ((index == 2 and threat) or (index < 2 and threat and self.stamina > 25 and distance > 80 * self.scale)):
                choices.append(((6.5 if danger else 4.0) + (0.5 if index == 2 else 0.0), index))
        if choices:
            _, best = max((priority + random.uniform(-0.35, 0.35), index) for priority, index in choices)
            self.use_skill(best, ball)

    def on_ball_hit(self, extra_stamina_cost=0.0):
        if self.hit_cooldown_timer > 0 or self.is_broken:
            return False
        self.hit_cooldown_timer = HIT_COOLDOWN
        self.consume_stamina(STAMINA_COST_ON_HIT + extra_stamina_cost)
        return True

    def stamina_cost(self, amount):
        if self.doubles:
            amount *= DOUBLES_STAMINA_MULTIPLIER
        if self.giant_timer > 0:
            amount *= 0.75
        return max(0.0, amount)

    def consume_stamina(self, amount):
        spent = min(self.stamina, self.stamina_cost(amount))
        self.stamina -= spent
        old_sp = self.sp
        self.sp = min(MAX_SP * MAX_SMASH_STOCK, self.sp + spent)
        if int(old_sp // MAX_SP) < int(self.sp // MAX_SP):
            self.sp_flash_timer = SP_READY_FLASH_DURATION
        if self.stamina <= 0:
            self.stamina = 0.0
            self.break_timer = BREAK_DURATION

    def draw_card(self):
        if self.deck:
            idx = random.randrange(len(self.deck))
            return self.deck.pop(idx)
        return "heal"

    def use_skill(self, slot_idx, ball):
        if slot_idx < 0 or slot_idx >= 4:
            return

        skill = self.slots[slot_idx]
        if skill is None:
            return

        if self.fixed_team and slot_idx < 3:
            if self.is_broken or self.slot_cooldowns[slot_idx] > 0:
                return
            if slot_idx < 2 and not self.has_basic_uses(slot_idx):
                return
            special = slot_idx == 2
            if skill == "Power":
                if special:
                    self.power_timer = POWER_DURATION
                else:
                    self.basic_power_timer = 4.0
            elif skill == "Rainbless":
                if special:
                    self.heal_timer = 5.0
                else:
                    self.restore_hp(BASIC_HEAL_AMOUNT)
                    self.add_shield(BASIC_HEAL_AMOUNT, BASIC_HEAL_SHIELD_DURATION)
            elif skill == "Speed":
                if special:
                    self.speed_timer = SPEED_DURATION
                else:
                    dx, dy = self.move_input
                    length = math.hypot(dx, dy)
                    if length < 0.1 or self.stamina <= self.stamina_cost(10):
                        return
                    self.dash_direction = (dx / length, dy / length)
                    self.dash_timer = DASH_DURATION
                    self.consume_stamina(10)
            elif skill == "Giant":
                if special:
                    self.giant_timer = 4.0
                else:
                    amount = DOUBLES_BASIC_STAMINA_RECOVERY if self.doubles else MAX_STAMINA / 4
                    self.stamina = min(MAX_STAMINA, self.stamina + amount)
            if special:
                self.slot_cooldowns[2] = FIXED_COOLDOWNS[2]
            else:
                if skill != "Speed":
                    self.basic_uses[slot_idx] -= 1
                self.slot_cooldowns[0] = self.slot_cooldowns[1] = FIXED_COOLDOWNS[slot_idx]
            return

        if skill != "Smash Ball" and self.skill_cooldown > 0:
            return

        if self.is_broken and skill != "speed":
            return

        if skill == "Smash Ball" and (self.sp < MAX_SP or ball.is_smashed):
            return

        if skill == "heal":
            self.restore_hp(HEAL_AMOUNT)
            self.deck.extend(["heal", "power"])
            cd = SKILL_COOLDOWN

        elif skill == "power":
            self.power_timer = POWER_DURATION
            self.deck.extend(["power", "speed"])
            cd = SKILL_COOLDOWN

        elif skill == "speed":
            self.break_timer = 0.0
            self.stamina = MAX_STAMINA
            self.speed_timer = SPEED_DURATION
            self.deck.extend(["heal", "speed"])
            cd = SKILL_COOLDOWN

        elif skill == "Smash Ball":
            ball.activate_smash(self.pid)
            self.sp -= MAX_SP
            self.sp_flash_timer = 0.0
            cd = SMASH_COOLDOWN

        else:
            return

        if skill != "Smash Ball":
            self.slots[slot_idx] = self.draw_card()
        self.skill_cooldown = max(self.skill_cooldown, cd)


class Ball:
    def __init__(self, img, smash_img=None, scale=1.0, level_growth=1.0):
        self.img = img
        self.smash_img = smash_img
        self.scale = scale
        self.level_growth = level_growth
        self.radius = max(1, round(BALL_RADIUS * scale))
        self.elapsed = 0.0
        self.hit_count = 0
        self.speed_hit_credit = 0.0
        self.aura_timers = {1: 0.0, 2: 0.0}
        self.aura_locked = {1: False, 2: False}
        self.in_aura = {1: False, 2: False}
        self.rubbing = {1: 0.0, 2: 0.0}
        self.castle_damage_cooldowns = {1: 0.0, 2: 0.0}
        self.curve_rate = 0.0
        self.spin_elapsed = 0.0
        self.reset()

    @property
    def normal_speed(self):
        growth = (self.elapsed * BALL_SPEED_PER_SECOND + self.speed_hit_credit * BALL_SPEED_PER_HIT) * self.level_growth
        return min(MAX_BALL_SPEED, BALL_BASE_SPEED + growth) * self.scale

    def reset(self):
        self.x = float(CENTER_X)
        self.y = float((FIELD_TOP + FIELD_BOTTOM) // 2)
        angle = random.choice([random.uniform(-0.5, 0.5), random.uniform(math.pi - 0.5, math.pi + 0.5)])
        self.vx = math.cos(angle) * self.normal_speed
        self.vy = math.sin(angle) * self.normal_speed
        self.smash_owner = None
        self.last_touch_pid = None

    @property
    def is_smashed(self):
        return self.smash_owner is not None

    def activate_smash(self, owner_pid):
        if not self.is_smashed:
            self.vx *= 2.0
            self.vy *= 2.0
        self.smash_owner = owner_pid
        self.last_touch_pid = owner_pid

    def clear_smash(self):
        if self.is_smashed:
            speed = math.hypot(self.vx, self.vy)
            if speed > 0:
                self.vx = (self.vx / speed) * self.normal_speed
                self.vy = (self.vy / speed) * self.normal_speed
            self.smash_owner = None

    def update(self, dt, p1, p2, extra_players=()):
        self.elapsed += dt
        players = (p1, p2, *extra_players)
        for player in players:
            self.aura_timers.setdefault(player.pid, 0.0)
            self.aura_locked.setdefault(player.pid, False)
            self.in_aura.setdefault(player.pid, False)
            self.rubbing.setdefault(player.pid, 0.0)
        normal_speed = self.normal_speed
        for player in players:
            player.base_speed = (BALL_BASE_SPEED + PLAYER_SPEED_MARGIN
                                 + (normal_speed / self.scale - BALL_BASE_SPEED) * PLAYER_SPEED_GROWTH_RATIO) * player.scale
            player.attack_growth = int(self.elapsed * self.level_growth / ATTACK_GROWTH_INTERVAL) * ATTACK_GROWTH_AMOUNT

        speed = math.hypot(self.vx, self.vy)
        target_speed = normal_speed * (2.0 if self.is_smashed else 1.0)
        if speed:
            self.vx *= target_speed / speed
            self.vy *= target_speed / speed

        # Substep both motions so even a moving core cannot cross the ball.
        relative_speed = target_speed + max(math.hypot(p.vx, p.vy) for p in players)
        steps = max(1, math.ceil(relative_speed * dt / (self.radius / 2)))
        step_dt = dt / steps
        for step in range(steps):
            for pid in self.castle_damage_cooldowns:
                self.castle_damage_cooldowns[pid] = max(0.0, self.castle_damage_cooldowns[pid] - step_dt)
            if self.curve_rate:
                start_time = self.spin_elapsed
                self.spin_elapsed += step_dt
                active_dt = max(0.0, self.spin_elapsed - max(start_time, SPIN_DELAY))
                start_strength = min(1.0, max(0.0, (start_time - SPIN_DELAY) / SPIN_RAMP_DURATION))
                end_strength = min(1.0, max(0.0, (self.spin_elapsed - SPIN_DELAY) / SPIN_RAMP_DURATION))
                max_turn_rate = math.hypot(self.vx, self.vy) / (MIN_SPIN_TURN_RADIUS * self.scale)
                turn_rate = max(-max_turn_rate, min(max_turn_rate, self.curve_rate))
                angle = turn_rate * (start_strength + end_strength) * 0.5 * active_dt
                cosine, sine = math.cos(angle), math.sin(angle)
                self.vx, self.vy = (self.vx * cosine - self.vy * sine,
                                    self.vx * sine + self.vy * cosine)
            self.x += self.vx * step_dt
            self.y += self.vy * step_dt

            if self.y - self.radius <= FIELD_TOP:
                self.y = FIELD_TOP + self.radius
                self.vy = abs(self.vy)
            elif self.y + self.radius >= FIELD_BOTTOM:
                self.y = FIELD_BOTTOM - self.radius
                self.vy = -abs(self.vy)

            for p in players:
                opponents = [other for other in players if other.side != p.side]
                remaining = dt - (step + 1) * step_dt
                px, py = p.x - p.vx * remaining, p.y - p.vy * remaining
                dx, dy = self.x - px, self.y - py
                dist = math.hypot(dx, dy)
                if dist >= self.radius + p.radius:
                    if self.in_aura[p.pid]:
                        spin = self.rubbing[p.pid]
                        self.curve_rate = spin if abs(spin) >= MIN_SPIN_RATE else 0.0
                        if self.curve_rate and not p.is_broken:
                            p.consume_stamina(abs(spin) * SPIN_STAMINA_COST_PER_RATE)
                        self.spin_elapsed = 0.0
                        self.in_aura[p.pid] = False
                        self.rubbing[p.pid] = 0.0
                    self.aura_timers[p.pid] = 0.0
                    self.aura_locked[p.pid] = False
                    continue

                p.stamina_regen_delay = STAMINA_REGEN_DELAY * (DOUBLES_STAMINA_MULTIPLIER if p.doubles else 1.0)
                if not self.in_aura[p.pid]:
                    self.in_aura[p.pid] = True
                    self.rubbing[p.pid] = 0.0
                    self.curve_rate = 0.0
                    self.spin_elapsed = 0.0
                if not p.is_broken:
                    p.consume_stamina(AURA_STAMINA_COST_PER_SEC * step_dt)

                core_dist = self.radius + p.core_radius
                core_contact = dist <= core_dist
                nx, ny = (dx / dist, dy / dist) if dist else (1.0 if p.side == 1 else -1.0, 0.0)
                if not p.is_broken:
                    depth = min(1.0, max(0.0, (self.radius + p.radius - dist)
                                         / (p.radius - p.core_radius)))
                    tangent_speed = -p.vx * ny + p.vy * nx
                    self.rubbing[p.pid] += tangent_speed / self.scale * depth * CURVE_FROM_RUBBING * step_dt
                # Only a player moving toward the ball faster than the ball's
                # speed can press into the aura before it responds.
                pressing = p.vx * nx + p.vy * ny > math.hypot(self.vx, self.vy)
                if not self.aura_locked[p.pid] and not p.is_broken:
                    self.aura_timers[p.pid] += step_dt
                ready = (not p.is_broken and not self.aura_locked[p.pid]
                         and (not pressing or self.aura_timers[p.pid] >= AURA_CONTACT_DELAY))
                if not core_contact and not ready:
                    continue

                extra_cost = POWER_EXTRA_STAMINA_DMG if any(opponent.power_timer > 0 for opponent in opponents) else 0.0
                smash_player = next((other for other in players if other.pid == self.smash_owner), None)
                if self.is_smashed and smash_player is not None and smash_player.side != p.side:
                    extra_cost += SMASH_EXTRA_STAMINA_COST
                hit = not self.aura_locked[p.pid] and p.on_ball_hit(extra_cost)
                if hit:
                    self.clear_smash()
                    self.last_touch_pid = p.pid
                    self.hit_count += 1
                    penetration = min(1.0, max(0.0, (self.radius + p.radius - dist)
                                               / (p.radius - p.core_radius)))
                    self.speed_hit_credit += 1.0 + penetration * BALL_DEEP_HIT_BONUS
                    self.aura_locked[p.pid] = True
                    self.aura_timers[p.pid] = 0.0
                    if not core_contact:
                        self.vx = nx * self.normal_speed
                        self.vy = ny * self.normal_speed
                        if not pressing:
                            self.x = px + nx * (self.radius + p.radius + 0.01)
                            self.y = py + ny * (self.radius + p.radius + 0.01)
                if core_contact:
                    # Reflect the inward relative velocity against the moving core.
                    inward = (self.vx - p.vx) * nx + (self.vy - p.vy) * ny
                    if inward < 0:
                        self.vx -= 2 * inward * nx
                        self.vy -= 2 * inward * ny
                    if hit and p.giant_timer > 0:
                        self.vx += nx * self.normal_speed * GIANT_OUTWARD_IMPULSE
                        self.vy += ny * self.normal_speed * GIANT_OUTWARD_IMPULSE
                    self.x = px + nx * (core_dist + 0.01)
                    self.y = py + ny * (core_dist + 0.01)

            if self.x - self.radius <= FIELD_LEFT:
                self.x = FIELD_LEFT + self.radius
                self.vx = abs(self.vx)
                attacker = next((p for p in players if p.pid == self.last_touch_pid and p.side == 2), p2)
                self._damage_castle(target_player=p1, attacker=attacker)
                self.clear_smash()
                self.curve_rate = 0.0
                self.rubbing = {p.pid: 0.0 for p in players}
            elif self.x + self.radius >= FIELD_RIGHT:
                self.x = FIELD_RIGHT - self.radius
                self.vx = -abs(self.vx)
                attacker = next((p for p in players if p.pid == self.last_touch_pid and p.side == 1), p1)
                self._damage_castle(target_player=p2, attacker=attacker)
                self.clear_smash()
                self.curve_rate = 0.0
                self.rubbing = {p.pid: 0.0 for p in players}

    def _damage_castle(self, target_player, attacker):
        if self.castle_damage_cooldowns[target_player.pid] > 0:
            return
        dmg = attacker.current_atk
        if self.smash_owner == attacker.pid:
            dmg *= 2
        if target_player.doubles:
            dmg = math.ceil(dmg * DOUBLES_DAMAGE_MULTIPLIER)
        dmg = target_player.absorb_damage(dmg)
        target_player.hp = max(0, target_player.hp - dmg)
        self.castle_damage_cooldowns[target_player.pid] = CASTLE_DAMAGE_COOLDOWN


def draw_howto_panel(screen, font_s, font_m, use_jp):
    panel_w, panel_h = 980, 390
    px = CENTER_X - panel_w // 2
    py = 255
    pygame.draw.rect(screen, PANEL_BG, (px, py, panel_w, panel_h), border_radius=12)
    pygame.draw.rect(screen, CYAN, (px, py, panel_w, panel_h), 2, border_radius=12)

    if use_jp:
        header = font_m.render("【 遊び方・ルールガイド 】", True, YELLOW)
        left_lines = [
            ("■ 勝利条件", YELLOW),
            ("  ボールを弾いて相手の城（左右の壁）に当て、", WHITE),
            ("  先に相手のHP（120）を0にしたら勝利！", WHITE),
            ("", WHITE),
            ("■ 操作方法", YELLOW),
            ("  1P：WASD または左クリック長押しで移動 ／ 1〜4でスキル", WHITE),
            ("      カーソルが離れるほど速く移動", WHITE),
            ("  2P：IJKL で移動 ／ 7, 8, 9, 0 でスキル発動", WHITE),
            ("", WHITE),
            ("■ スタミナ と Break（スタン）", YELLOW),
            ("  反射時ST-4（スマッシュは-13）、接触中-5/秒。", WHITE),
            ("  離れて1秒後に回復+4/秒。スピンでも消費。", WHITE),
            ("  STが0になると3秒間 Break状態 になり、", WHITE),
            ("  移動速度が0.1倍に低下＆オーラが無効！", RED),
        ]
        right_lines = [
            ("■ スキルカード（使用後に山札へ新カード追加）", YELLOW),
            ("  [heal]  HPを40回復（山札に heal, power 追加）", GREEN),
            ("  [power] 4秒間 ATK+20＆相手のST削り+5", RED),
            ("          （山札に power, speed 追加）", WHITE),
            ("  [speed] Break即解除＋ST全快＋4秒間 速度2倍", CYAN),
            ("          （山札に heal, speed 追加）", WHITE),
            ("", WHITE),
            ("■ 必殺技 [Smash Ball]", YELLOW),
            ("  ST消費と同じ量のSPがたまり、50で使用可能！", WHITE),
            ("  4枚目：1Pは4キー、2Pは0キー / 下ボタン・R2", YELLOW),
            ("  ・通常スキルのクールダウン中でも割り込み発動OK", WHITE),
            ("  ・次のヒットまで ボール速度2倍＆ダメージ2倍！", YELLOW),
        ]
    else:
        header = font_m.render("[ HOW TO PLAY & RULES ]", True, YELLOW)
        left_lines = [
            ("WIN CONDITION", YELLOW),
            ("  Hit the ball into the opponent's wall (castle).", WHITE),
            ("  Reduce enemy HP (120) to 0 to win!", WHITE),
            ("", WHITE),
            ("CONTROLS", YELLOW),
            ("  1P: Move [W A S D] or hold left mouse / Skills [1-4]", WHITE),
            ("      Move faster as the cursor gets farther away.", WHITE),
            ("  2P: Move [I J K L]  /  Skills [7 8 9 0]", WHITE),
            ("", WHITE),
            ("STAMINA & BREAK", YELLOW),
            ("  Hits: -4 ST (smash: -13); aura contact: -5/s.", WHITE),
            ("  Regen +4/s after 1s away. Spin costs extra ST.", WHITE),
            ("  At 0 ST, you enter BREAK for 3s:", WHITE),
            ("  0.1x move speed & aura disabled!", RED),
        ]
        right_lines = [
            ("SKILLS (Adds new cards to deck on use)", YELLOW),
            ("  [heal]  Restore 40 HP (+heal, +power)", GREEN),
            ("  [power] +20 ATK & +5 enemy ST drain for 4s", RED),
            ("          (+power, +speed)", WHITE),
            ("  [speed] Cure BREAK, full ST, 2x speed for 4s", CYAN),
            ("          (+heal, +speed)", WHITE),
            ("", WHITE),
            ("ULTIMATE: [Smash Ball]", YELLOW),
            ("  Spend ST to gain SP; use at 50 SP!", WHITE),
            ("  Slot 4: 1P 4 / 2P 0 / controller bottom or R2.", YELLOW),
            ("  - Can be used even during skill cooldown!", WHITE),
            ("  - 2x Ball Speed & 2x Damage until next hit!", YELLOW),
        ]

    screen.blit(header, (CENTER_X - header.get_width() // 2, py + 14))
    pygame.draw.line(screen, GRAY, (CENTER_X, py + 52), (CENTER_X, py + panel_h - 18), 1)

    for idx, (text, col) in enumerate(left_lines):
        surf = font_s.render(text, True, col)
        screen.blit(surf, (px + 28, py + 56 + idx * 26))

    for idx, (text, col) in enumerate(right_lines):
        surf = font_s.render(text, True, col)
        screen.blit(surf, (CENTER_X + 24, py + 56 + idx * 26))


def team_is_valid(team):
    return len(set(team)) == len(team)


def cycle_doubles_roles(assignments, index, direction):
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


def apply_online_snapshot(players, ball, state):
    player_fields = ("x", "y", "hp", "stamina", "break_timer", "hit_cooldown_timer",
                     "power_timer", "speed_timer", "skill_cooldown", "slots", "deck",
                     "sp", "sp_flash_timer", "base_speed", "attack_growth", "vx", "vy",
                     "fixed_team", "slot_cooldowns", "basic_power_timer", "heal_timer",
                     "giant_timer", "radius", "dash_timer", "dash_direction", "basic_uses", "shields")
    ball_fields = ("x", "y", "vx", "vy", "elapsed", "hit_count", "smash_owner",
                   "last_touch_pid", "curve_rate", "spin_elapsed", "speed_hit_credit")
    for player, data in zip(players, state.get("players", [])):
        for field in player_fields:
            if field in data:
                setattr(player, field, data[field])
        player.is_cpu = False
    data = state.get("ball", {})
    for field in ball_fields:
        if field in data:
            setattr(ball, field, data[field])


def predict_online_player(player, move, dt):
    if player.dash_timer > 0:
        return  # The server controls the dash direction and timing.
    dx, dy = move
    length = math.hypot(dx, dy)
    if length > MOUSE_MAX_SPEED_MULTIPLIER:
        dx *= MOUSE_MAX_SPEED_MULTIPLIER / length
        dy *= MOUSE_MAX_SPEED_MULTIPLIER / length
    player.x += dx * player.current_speed * dt
    player.y += dy * player.current_speed * dt
    base_radius = PLAYER_RADIUS * player.scale
    player.y = max(FIELD_TOP + base_radius, min(FIELD_BOTTOM - base_radius, player.y))
    if player.side == 1:
        player.x = max(FIELD_LEFT + player.core_radius + PLAYER_CASTLE_CORE_GAP * player.scale, min(LEFT_MOVE_LIMIT - player.core_radius, player.x))
    else:
        player.x = max(RIGHT_MOVE_LIMIT + player.core_radius, min(FIELD_RIGHT - player.core_radius - PLAYER_CASTLE_CORE_GAP * player.scale, player.x))


def controller_skill_edges(data):
    return [pressed or (index == 3 and data["confirm_edge"])
            for index, pressed in enumerate(data["skill_edges"])]


def mouse_move_input(player_pos, mouse_pos):
    dx = mouse_pos[0] - player_pos[0]
    dy = mouse_pos[1] - player_pos[1]
    distance = math.hypot(dx, dy)
    if distance == 0:
        return (0.0, 0.0)
    strength = MOUSE_MAX_SPEED_MULTIPLIER * min(1.0, distance / MOUSE_CONTROL_DISTANCE)
    return (dx / distance * strength, dy / distance * strength)


def doubles_player_label(player):
    return f"{player.control_id}P" if player.control_id else f"CPU{1 if player.pid in (1, 2) else 2}"


def draw_health_bar(screen, player, x, y, width, height):
    hp = max(0.0, min(MAX_HP, player.hp))
    total = min(MAX_HP, hp + player.shield_amount)
    hp_width = round(width * hp / MAX_HP)
    total_width = round(width * total / MAX_HP)
    pygame.draw.rect(screen, DARK_GRAY, (x, y, width, height))
    pygame.draw.rect(screen, GREEN if hp / MAX_HP > 0.3 else RED, (x, y, hp_width, height))
    if total_width > hp_width:
        pygame.draw.rect(screen, CYAN, (x + hp_width, y, total_width - hp_width, height))
    return total


def draw_doubles_stamina(screen, player):
    if player.stamina >= MAX_STAMINA:
        return
    width, height = 6, 38
    x = max(0, min(WIDTH - width, round(player.x + player.radius + 5)))
    y = max(FIELD_TOP + 2, round(player.y - player.radius - 5))
    rect = pygame.Rect(x, y, width, height)
    pygame.draw.rect(screen, BLACK, rect, border_radius=2)
    fill = max(0, min(height - 2, round((height - 2) * player.stamina / MAX_STAMINA)))
    pygame.draw.rect(screen, RED if player.is_broken else CYAN, (x + 1, y + height - 1 - fill, width - 2, fill))
    pygame.draw.rect(screen, WHITE, rect, 1, border_radius=2)


def draw_doubles_sp_gauge(screen, player, x, font):
    width, y = 122, 47
    rect = pygame.Rect(x, y, width, 17)
    pygame.draw.rect(screen, DARK_GRAY, rect, border_radius=3)
    progress = (player.sp % MAX_SP) / MAX_SP
    pygame.draw.rect(screen, (165, 105, 235), (x + 1, y + 1, round((width - 2) * progress), 15), border_radius=2)
    pygame.draw.rect(screen, (185, 150, 225), rect, 1, border_radius=3)
    text = font.render(f"{doubles_player_label(player)} SP", True, WHITE)
    screen.blit(text, (x + 5, y + 1))
    stocks = min(MAX_SMASH_STOCK, int(player.sp // MAX_SP))
    for index in range(stocks):
        center_x, center_y = x + 8 + index * 19, 76
        flash = player.sp_flash_timer / SP_READY_FLASH_DURATION if index == stocks - 1 else 0.0
        if flash > 0:
            glow = pygame.Surface((25, 25), pygame.SRCALPHA)
            pygame.draw.circle(glow, (205, 145, 255, int(100 * flash)), (12, 12), 10)
            screen.blit(glow, (center_x - 12, center_y - 12))
        outer, inner = 7, 2
        points = [(center_x, center_y - outer), (center_x + inner, center_y - inner),
                  (center_x + outer, center_y), (center_x + inner, center_y + inner),
                  (center_x, center_y + outer), (center_x - inner, center_y + inner),
                  (center_x - outer, center_y), (center_x - inner, center_y - inner)]
        color = (round(175 + 80 * flash), round(105 + 145 * flash), 255)
        pygame.draw.polygon(screen, color, points)
        pygame.draw.polygon(screen, (235, 215, 255), points, 1)


def draw_power_ball_effect(screen, ball, players, elapsed):
    if not any(player.power_timer > 0 for player in players):
        return
    margin = ball.radius + 35
    effect = pygame.Surface((margin * 2 + 1, margin * 2 + 1), pygame.SRCALPHA)
    for index in range(8):
        angle = elapsed * 2.5 + index * math.tau / 8
        radius = ball.radius + 7 + 3 * math.sin(elapsed * 7 + index)
        x = margin + math.cos(angle) * radius
        y = margin + math.sin(angle) * radius
        outer = (round(x + math.cos(angle) * 8), round(y + math.sin(angle) * 8))
        pygame.draw.line(effect, (255, 105, 55, 190), (round(x), round(y)), outer, 3)
        pygame.draw.circle(effect, (255, 215, 130, 210), (round(x), round(y)), 2)
    screen.blit(effect, (round(ball.x) - margin, round(ball.y) - margin))


def draw_special_effect(screen, player, elapsed):
    if not player.fixed_team:
        return
    skill = player.fixed_team[2]
    active = {"Power": player.power_timer, "Rainbless": player.heal_timer,
              "Speed": player.speed_timer, "Giant": player.giant_timer}.get(skill, 0)
    if active <= 0:
        return

    margin = player.radius + 45
    effect = pygame.Surface((margin * 2 + 1, margin * 2 + 1), pygame.SRCALPHA)
    if skill == "Power":
        for index in range(6):
            angle = elapsed * 2.8 + index * math.tau / 6
            radius = player.radius + 12 + 3 * math.sin(elapsed * 7 + index)
            x = margin + math.cos(angle) * radius
            y = margin + math.sin(angle) * radius
            tip = (round(x + math.cos(angle) * 8), round(y + math.sin(angle) * 8))
            pygame.draw.line(effect, (255, 105, 65, 210), (round(x), round(y)), tip, 3)
            pygame.draw.circle(effect, (255, 220, 150, 190), (round(x), round(y)), 2)
    elif skill == "Rainbless":
        for index in range(7):
            phase = (elapsed * 0.65 + index / 7) % 1.0
            x = margin + 24 * math.sin(index * 2.4 + elapsed * 1.2)
            y = margin + 38 - phase * 76
            alpha = int(190 * math.sin(math.pi * phase))
            pygame.draw.line(effect, (130, 245, 220, alpha), (round(x), round(y)), (round(x), round(y - 7)), 2)
            if index % 2 == 0:
                pygame.draw.line(effect, (220, 255, 240, alpha), (round(x - 3), round(y - 3)), (round(x + 3), round(y - 3)), 2)
    elif skill == "Speed":
        length = math.hypot(player.vx, player.vy)
        dx, dy = ((player.vx / length, player.vy / length) if length > 1 else
                  ((1.0, 0.0) if player.pid == 1 else (-1.0, 0.0)))
        for index in range(4):
            offset = (index - 1.5) * 9
            distance = 30 + ((elapsed * 95 + index * 17) % 27)
            x = margin - dx * distance - dy * offset
            y = margin - dy * distance + dx * offset
            end = (round(x - dx * 16), round(y - dy * 16))
            pygame.draw.line(effect, (130, 235, 255, 150), (round(x), round(y)), end, 2)
    elif skill == "Giant":
        radius = player.radius + 8
        for index in range(4):
            start = elapsed * 1.5 + index * math.tau / 4
            points = [(round(margin + radius * math.cos(start + step * 0.09)),
                       round(margin + radius * math.sin(start + step * 0.09))) for step in range(8)]
            pygame.draw.lines(effect, (205, 175, 255, 170), False, points, 2)
    screen.blit(effect, (round(player.x) - margin, round(player.y) - margin))


class ControllerManager:
    def __init__(self):
        self.devices = {}
        self.assignments = [None, None]
        self.previous = {}
        self.auto_assign = True

    def begin_assignment(self):
        self.assignments = [None, None]
        self.auto_assign = False

    def poll(self):
        if game_controller is None:
            return {}
        for device_id, controller in list(self.devices.items()):
            if not controller.attached():
                controller.quit()
                del self.devices[device_id]
                self.previous.pop(device_id, None)
                self.assignments = [None if assigned == device_id else assigned for assigned in self.assignments]
        for index in range(game_controller.get_count()):
            if not game_controller.is_controller(index):
                continue
            try:
                device_id = pygame.joystick.Joystick(index).get_instance_id()
                if device_id not in self.devices:
                    self.devices[device_id] = game_controller.Controller(index)
            except pygame.error:
                continue
        if self.auto_assign:
            for device_id in self.devices:
                if device_id not in self.assignments and None in self.assignments:
                    self.assignments[self.assignments.index(None)] = device_id

        inputs = {}
        for device_id, controller in self.devices.items():
            try:
                x = controller.get_axis(pygame.CONTROLLER_AXIS_LEFTX) / 32767.0
                y = controller.get_axis(pygame.CONTROLLER_AXIS_LEFTY) / 32767.0
                magnitude = math.hypot(x, y)
                strength = min(1.0, max(0.0, (magnitude - CONTROLLER_DEADZONE) / (1.0 - CONTROLLER_DEADZONE)))
                stick = (x / magnitude * strength, y / magnitude * strength) if magnitude else (0.0, 0.0)
                current = {
                    "skills": [bool(controller.get_button(i)) for i in (pygame.CONTROLLER_BUTTON_X, pygame.CONTROLLER_BUTTON_Y, pygame.CONTROLLER_BUTTON_B)] + [controller.get_axis(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) > 16384],
                    "confirm": bool(controller.get_button(pygame.CONTROLLER_BUTTON_A)),
                    "options": bool(controller.get_button(pygame.CONTROLLER_BUTTON_START)),
                    "guide": bool(controller.get_button(pygame.CONTROLLER_BUTTON_GUIDE)),
                    "vertical": -1 if y < -0.5 else 1 if y > 0.5 else 0,
                    "horizontal": -1 if x < -0.5 else 1 if x > 0.5 else 0,
                    "stick": stick,
                }
            except pygame.error:
                continue
            previous = self.previous.get(device_id, {})
            current["skill_edges"] = [pressed and not old for pressed, old in zip(current["skills"], previous.get("skills", [False] * 4))]
            for name in ("confirm", "options", "guide"):
                current[name + "_edge"] = current[name] and not previous.get(name, False)
            for name in ("vertical", "horizontal"):
                current[name + "_edge"] = current[name] if current[name] != previous.get(name, 0) else 0
            inputs[device_id] = current
            self.previous[device_id] = current
        return inputs

    def assign(self, device_id):
        if device_id not in self.assignments and None in self.assignments:
            self.assignments[self.assignments.index(None)] = device_id


async def main():
    pygame.init()
    if game_controller is not None:
        game_controller.init()
    controllers = ControllerManager()
    display = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
    screen = pygame.Surface((WIDTH, HEIGHT))

    def set_game_canvas(doubles):
        nonlocal screen
        set_match_geometry(doubles)
        if screen.get_size() != (WIDTH, HEIGHT):
            screen = pygame.Surface((WIDTH, HEIGHT))

    pygame.display.set_caption("Air Hockey Skill Battle")
    window = None
    if sys.platform != "emscripten":
        try:
            from pygame._sdl2.video import Window
            window = Window.from_display_module()
            window.maximize()
        except (ImportError, AttributeError, pygame.error):
            pass
    clock = pygame.time.Clock()

    font_s, font_m, font_l, use_jp = setup_fonts()

    p1_img = load_image_or_none("p1.png", (PLAYER_CORE_RADIUS * 2, PLAYER_CORE_RADIUS * 2))
    p2_img = load_image_or_none("p2.png", (PLAYER_CORE_RADIUS * 2, PLAYER_CORE_RADIUS * 2))
    ball_img = load_image_or_none("ball.png", (BALL_RADIUS * 2, BALL_RADIUS * 2))
    smash_ball_img = load_image_or_none("smash.png", (BALL_RADIUS * 2, BALL_RADIUS * 2))
    card_imgs = {
        "heal": load_image_or_none("card_heal.png", (110, 85)),
        "power": load_image_or_none("card_power.png", (110, 85)),
        "speed": load_image_or_none("card_speed.png", (110, 85)),
        "Smash Ball": load_image_or_none("card_smash.png", (110, 85)),
    }

    p2_is_cpu = True
    fixed_mode = False
    doubles_mode = False
    doubles_assignments = ["1P", "CPU", "2P", "CPU"]
    doubles_cpu_teams = [random.sample(CHARACTERS, 3) for _ in range(4)]
    doubles_cursor = 0
    extra_players = []
    online_mode = "--online" in sys.argv
    server_address = os.environ.get("SMASH_SERVER", "127.0.0.1:8765")
    if "--server" in sys.argv:
        server_index = sys.argv.index("--server")
        if server_index + 1 < len(sys.argv):
            server_address = sys.argv[server_index + 1]
    online_client = None
    online_message = ""
    room_action = "create"
    room_code = ""
    room_menu_selection = 0
    lobby_cursor = 0
    lobby_selection = []
    online_stock_limit = 1
    teams = [["Power", "Rainbless", "Speed"], ["Power", "Rainbless", "Giant"]]
    cpu_team = random.sample(CHARACTERS, 3)
    setup_player = 0
    setup_slot = 0
    setup_slots = [0, 0]
    setup_ready = [False, False]
    show_help_in_game = False
    match_elapsed = 0.0

    def create_game():
        nonlocal match_elapsed, extra_players
        set_game_canvas(doubles_mode and not online_mode)
        match_elapsed = 0.0
        extra_players = []
        if doubles_mode and not online_mode:
            left_health, right_health = [MAX_HP], [MAX_HP]
            left_shields, right_shields = [], []
            seat_info = ((1, 1, 0.34), (3, 1, 0.66), (2, 2, 0.34), (4, 2, 0.66))
            double_players = []
            for seat, (pid, side, y_ratio) in enumerate(seat_info):
                role = doubles_assignments[seat]
                control = 1 if role == "1P" else 2 if role == "2P" else None
                key_map = ({"up": pygame.K_w, "down": pygame.K_s, "left": pygame.K_a, "right": pygame.K_d}
                           if control != 2 else {"up": pygame.K_i, "down": pygame.K_k, "left": pygame.K_j, "right": pygame.K_l})
                skill_keys = ([pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4] if control != 2
                              else [pygame.K_7, pygame.K_8, pygame.K_9, pygame.K_0])
                team = teams[control - 1] if control else doubles_cpu_teams[seat]
                img = p1_img if side == 1 else p2_img
                if img:
                    diameter = max(2, round(PLAYER_CORE_RADIUS * 2 * DOUBLES_SCALE))
                    img = pygame.transform.smoothscale(img, (diameter, diameter))
                player = Player(pid, FIELD_LEFT + 130 if side == 1 else FIELD_RIGHT - 130,
                                FIELD_TOP + (FIELD_BOTTOM - FIELD_TOP) * y_ratio,
                                BLUE if side == 1 else RED, key_map, skill_keys, img,
                                is_cpu=control is None, fixed_team=team, side=side,
                                scale=DOUBLES_SCALE, health=left_health if side == 1 else right_health,
                                control_id=control, shields=left_shields if side == 1 else right_shields)
                player.doubles = True
                double_players.append(player)
            double_players[0].teammate, double_players[1].teammate = double_players[1], double_players[0]
            double_players[2].teammate, double_players[3].teammate = double_players[3], double_players[2]
            p1, p2 = double_players[0], double_players[2]
            extra_players = [double_players[1], double_players[3]]
            diameter = max(2, round(BALL_RADIUS * 2 * DOUBLES_SCALE))
            scaled_ball = pygame.transform.smoothscale(ball_img, (diameter, diameter)) if ball_img else None
            scaled_smash = pygame.transform.smoothscale(smash_ball_img, (diameter, diameter)) if smash_ball_img else None
            return p1, p2, Ball(scaled_ball, scaled_smash, scale=DOUBLES_SCALE,
                                 level_growth=DOUBLES_LEVEL_GROWTH)
        p1 = Player(
            1, FIELD_LEFT + 140, (FIELD_TOP + FIELD_BOTTOM) // 2, BLUE,
            {"up": pygame.K_w, "down": pygame.K_s, "left": pygame.K_a, "right": pygame.K_d},
            [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4],
            p1_img,
            is_cpu=False,
            fixed_team=teams[0] if fixed_mode or online_mode else None,
        )
        p2 = Player(
            2, FIELD_RIGHT - 140, (FIELD_TOP + FIELD_BOTTOM) // 2, RED,
            {"up": pygame.K_i, "down": pygame.K_k, "left": pygame.K_j, "right": pygame.K_l},
            [pygame.K_7, pygame.K_8, pygame.K_9, pygame.K_0],
            p2_img,
            is_cpu=p2_is_cpu and not online_mode,
            fixed_team=(cpu_team if p2_is_cpu and not online_mode else teams[1]) if fixed_mode or online_mode else None,
        )
        ball = Ball(ball_img, smash_ball_img)
        return p1, p2, ball

    def start_online():
        nonlocal online_client, online_message, p1, p2, ball, winner, state, show_help_in_game
        try:
            online_client = OnlineClient(server_address, teams[0],
                                         room_code=room_code if room_action == "join" else None,
                                         create_room=room_action == "create")
            online_client.start()
        except (OSError, ValueError) as exc:
            if online_client is not None:
                online_client.close()
            online_client = None
            online_message = f"Connection failed: {exc}"
            return
        p1, p2, ball = create_game()
        p1.is_cpu = p2.is_cpu = False
        winner = None
        show_help_in_game = False
        online_message = "Waiting for opponent..."
        state = "connecting"

    def leave_online():
        nonlocal online_client
        if online_client is not None:
            online_client.close()
            online_client = None

    def toggle_lobby_selection():
        nonlocal online_message, lobby_cursor
        if online_client is None or not online_client.is_owner or not online_client.roster:
            return
        lobby_cursor %= len(online_client.roster)
        member_id = online_client.roster[lobby_cursor].get("id")
        if not isinstance(member_id, int):
            return
        if member_id in lobby_selection:
            lobby_selection.remove(member_id)
        elif len(lobby_selection) < 2:
            lobby_selection.append(member_id)
        else:
            online_message = ("選択できるのは2人までです。" if use_jp
                              else "Select no more than two players.")

    def start_lobby_match():
        nonlocal online_message
        if online_client is None or not online_client.is_owner:
            return
        if len(lobby_selection) != 2:
            online_message = ("対戦する2人を選択してください。" if use_jp
                              else "Select two players to start the match.")
            return
        try:
            online_client.start_match(list(lobby_selection))
        except OSError as exc:
            online_message = f"Match start failed: {exc}"

    def back_to_title():
        nonlocal state
        leave_online()
        state = "title"

    def cycle_character(player_index, slot_index, direction):
        team = teams[player_index]
        index = CHARACTERS.index(team[slot_index])
        team[slot_index] = CHARACTERS[(index + direction) % len(CHARACTERS)]

    def cycle_doubles_assignment(index, direction):
        cycle_doubles_roles(doubles_assignments, index, direction)

    p1, p2, ball = create_game()
    state = "title"
    winner = None
    gameover_selection = 0
    pause_selection = 0
    options_selection = 0
    options_return = "title"
    pairing_return = "title"

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        dt = min(dt, 0.05)

        pairing_events = []
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif (state == "pairing" and event.type == pygame.CONTROLLERBUTTONDOWN
                  and event.button in (pygame.CONTROLLER_BUTTON_GUIDE, pygame.CONTROLLER_BUTTON_A)):
                pairing_events.append(getattr(event, "instance_id", getattr(event, "which", None)))
            elif event.type == pygame.KEYDOWN:
                if state == "title":
                    if event.key == pygame.K_c:
                        p2_is_cpu = not p2_is_cpu
                        p2.is_cpu = p2_is_cpu
                    elif event.key == pygame.K_o:
                        online_mode = not online_mode
                        online_message = ""
                    elif event.key == pygame.K_m and not online_mode:
                        if not fixed_mode and not doubles_mode:
                            fixed_mode = True
                        elif fixed_mode:
                            fixed_mode, doubles_mode = False, True
                        else:
                            doubles_mode = False
                    elif event.key == pygame.K_ESCAPE:
                        options_return, options_selection, state = "title", 0, "options"
                    elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        if online_mode:
                            room_menu_selection = 0
                            lobby_selection.clear()
                            state = "room_menu"
                        elif doubles_mode:
                            doubles_cursor = 0
                            state = "doubles_setup"
                        elif fixed_mode:
                            if p2_is_cpu:
                                cpu_team = random.sample(CHARACTERS, 3)
                            setup_player, setup_slot = 0, 0
                            setup_slots = [0, 0]
                            setup_ready = [False, False]
                            state = "setup"
                        else:
                            p1, p2, ball = create_game()
                            winner = None
                            show_help_in_game = False
                            state = "playing"

                elif state == "doubles_setup":
                    if event.key in (pygame.K_UP, pygame.K_w):
                        doubles_cursor = (doubles_cursor - 1) % 4
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        doubles_cursor = (doubles_cursor + 1) % 4
                    elif event.key in (pygame.K_LEFT, pygame.K_a):
                        cycle_doubles_assignment(doubles_cursor, -1)
                    elif event.key in (pygame.K_RIGHT, pygame.K_d):
                        cycle_doubles_assignment(doubles_cursor, 1)
                    elif event.key == pygame.K_ESCAPE:
                        state = "title"
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        p2_is_cpu = "2P" not in doubles_assignments
                        doubles_cpu_teams = [random.sample(CHARACTERS, 3) for _ in range(4)]
                        setup_player, setup_slot, setup_slots = 0, 0, [0, 0]
                        setup_ready = [False, False]
                        state = "setup"

                elif state == "room_menu":
                    if event.key in (pygame.K_UP, pygame.K_w):
                        room_menu_selection = (room_menu_selection - 1) % 2
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        room_menu_selection = (room_menu_selection + 1) % 2
                    elif event.key == pygame.K_ESCAPE:
                        state = "title"
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        room_action = "create" if room_menu_selection == 0 else "join"
                        if room_action == "create":
                            setup_player, setup_slot, setup_slots = 0, 0, [0, 0]
                            setup_ready = [False, False]
                            state = "setup"
                        else:
                            room_code = ""
                            state = "room_code"

                elif state == "room_code":
                    if event.key == pygame.K_ESCAPE:
                        state = "room_menu"
                    elif event.key == pygame.K_BACKSPACE:
                        room_code = room_code[:-1]
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        if len(room_code) == 6:
                            room_action = "join"
                            setup_player, setup_slot, setup_slots = 0, 0, [0, 0]
                            setup_ready = [False, False]
                            state = "setup"
                    elif len(room_code) < 6 and event.unicode.upper() in "23456789ABCDEFGHJKLMNPQRSTUVWXYZ":
                        room_code += event.unicode.upper()

                elif state == "room_lobby":
                    if event.key in (pygame.K_UP, pygame.K_w) and online_client and online_client.roster:
                        lobby_cursor = (lobby_cursor - 1) % len(online_client.roster)
                    elif event.key in (pygame.K_DOWN, pygame.K_s) and online_client and online_client.roster:
                        lobby_cursor = (lobby_cursor + 1) % len(online_client.roster)
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        toggle_lobby_selection()
                    elif event.key == pygame.K_SPACE:
                        start_lobby_match()
                    elif event.key == pygame.K_ESCAPE:
                        back_to_title()

                elif state == "connecting":
                    if event.key == pygame.K_ESCAPE:
                        back_to_title()

                elif state == "setup":
                    key_player = 1 if not online_mode and not p2_is_cpu and event.key in (pygame.K_i, pygame.K_k, pygame.K_j, pygame.K_l, pygame.K_7) else setup_player
                    if not online_mode and not p2_is_cpu and event.key in (pygame.K_w, pygame.K_s, pygame.K_a, pygame.K_d, pygame.K_1):
                        key_player = 0
                    if event.key in (pygame.K_UP, pygame.K_w, pygame.K_i):
                        setup_ready[key_player] = False
                        setup_slots[key_player] = max(0, setup_slots[key_player] - 1)
                    elif event.key in (pygame.K_DOWN, pygame.K_s, pygame.K_k):
                        setup_ready[key_player] = False
                        setup_slots[key_player] = min(2, setup_slots[key_player] + 1)
                    elif event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_j):
                        setup_ready[key_player] = False
                        cycle_character(key_player, setup_slots[key_player], -1)
                    elif event.key in (pygame.K_RIGHT, pygame.K_d, pygame.K_l):
                        setup_ready[key_player] = False
                        cycle_character(key_player, setup_slots[key_player], 1)
                    elif event.key == pygame.K_TAB and not online_mode and not p2_is_cpu:
                        setup_player = 1 - setup_player
                    elif event.key == pygame.K_ESCAPE:
                        options_return, options_selection, state = "setup", 0, "options"
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_1, pygame.K_7):
                        setup_ready[key_player] = team_is_valid(teams[key_player])
                        if setup_ready[key_player] and (online_mode or p2_is_cpu or all(setup_ready)):
                            if online_mode:
                                start_online()
                            else:
                                p1, p2, ball = create_game()
                                winner = None
                                show_help_in_game = False
                                state = "playing"
                        elif setup_ready[key_player] and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            setup_player = 1 - key_player
                    setup_slot = setup_slots[setup_player]

                elif state == "options":
                    if event.key in (pygame.K_UP, pygame.K_w):
                        options_selection = max(0, options_selection - 1)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        options_selection = min(1, options_selection + 1)
                    elif event.key == pygame.K_ESCAPE:
                        state = options_return
                    elif event.key == pygame.K_RETURN:
                        if options_selection == 0:
                            state = options_return
                        else:
                            pairing_return, state = "options", "pairing"
                            controllers.begin_assignment()

                elif state == "pairing":
                    if event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                        state = pairing_return

                elif state == "playing":
                    if event.key == pygame.K_SPACE and online_client is None:
                        show_help_in_game = not show_help_in_game
                    elif event.key == pygame.K_ESCAPE:
                        leave_online()
                        p1, p2, ball = create_game()
                        show_help_in_game = False
                        state = "title"
                    elif not show_help_in_game and online_client is None:
                        for player in (p1, p2, *extra_players):
                            if not player.is_cpu:
                                for idx, k in enumerate(player.skill_keys):
                                    if event.key == k:
                                        player.use_skill(idx, ball)

                elif state == "paused":
                    if event.key in (pygame.K_UP, pygame.K_w):
                        pause_selection = max(0, pause_selection - 1)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        pause_selection = min(2 if online_client is not None else 3, pause_selection + 1)
                    elif event.key in (pygame.K_ESCAPE, pygame.K_SPACE):
                        state = "playing"
                    elif event.key == pygame.K_RETURN:
                        if online_client is not None and pause_selection == 1:
                            back_to_title()
                        elif pause_selection == (2 if online_client is not None else 3):
                            pairing_return, state = "paused", "pairing"
                            controllers.begin_assignment()
                        elif pause_selection:
                            p1, p2, ball = create_game()
                            winner = None
                            state = "title" if pause_selection == 2 else "playing"
                        else:
                            state = "playing"

                elif state == "gameover":
                    if online_client is not None:
                        if event.key in (pygame.K_SPACE, pygame.K_ESCAPE):
                            back_to_title()
                    elif event.key in (pygame.K_UP, pygame.K_w):
                        gameover_selection = 0
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        gameover_selection = 1
                    elif event.key == pygame.K_RETURN:
                        leave_online()
                        p1, p2, ball = create_game()
                        winner = None
                        state = "playing" if gameover_selection == 0 else "title"
                    elif event.key == pygame.K_r:
                        p1, p2, ball = create_game()
                        winner = None
                        state = "playing"
                    elif event.key in (pygame.K_SPACE, pygame.K_ESCAPE):
                        leave_online()
                        p1, p2, ball = create_game()
                        winner = None
                        state = "title"
        inputs = controllers.poll()
        sticks = [(0.0, 0.0), (0.0, 0.0)]
        if state == "pairing":
            for device_id in pairing_events:
                if device_id in inputs:
                    controllers.assign(device_id)
            for device_id, data in inputs.items():
                if data["guide_edge"] or data["confirm_edge"]:
                    controllers.assign(device_id)
                if data["options_edge"]:
                    state = pairing_return
                    break
        else:
            for player_index, device_id in enumerate(controllers.assignments):
                if device_id not in inputs:
                    continue
                data = inputs[device_id]
                sticks[player_index] = data["stick"]
                direction = data["vertical_edge"]
                horizontal = data["horizontal_edge"]
                original_state = state
                if data["options_edge"] and state in ("playing", "paused", "title", "setup", "doubles_setup", "gameover", "options", "connecting", "room_menu", "room_code", "room_lobby"):
                    if state == "playing":
                        show_help_in_game = False
                        pause_selection, state = 0, "paused"
                    elif state == "paused":
                        state = "playing"
                    elif state == "options":
                        state = options_return
                    elif state == "connecting":
                        leave_online()
                        state = "title"
                    elif state == "gameover" and online_client is not None:
                        back_to_title()
                    else:
                        options_return, options_selection, state = state, 0, "options"
                elif state == "options":
                    if direction:
                        options_selection = max(0, min(1, options_selection + direction))
                    if data["confirm_edge"]:
                        if options_selection == 0:
                            state = options_return
                        else:
                            pairing_return, state = "options", "pairing"
                            controllers.begin_assignment()
                elif state == "paused":
                    if direction:
                        pause_selection = max(0, min(2 if online_client is not None else 3, pause_selection + direction))
                    if data["confirm_edge"]:
                        if online_client is not None and pause_selection == 1:
                            leave_online()
                            state = "title"
                        elif pause_selection == (2 if online_client is not None else 3):
                            pairing_return, state = "paused", "pairing"
                            controllers.begin_assignment()
                        elif pause_selection:
                            p1, p2, ball = create_game()
                            winner = None
                            state = "title" if pause_selection == 2 else "playing"
                        else:
                            state = "playing"
                elif state == "gameover":
                    if online_client is not None:
                        if data["options_edge"]:
                            back_to_title()
                    elif direction:
                        gameover_selection = 0 if direction < 0 else 1
                    if data["confirm_edge"] and online_client is None:
                        p1, p2, ball = create_game()
                        winner = None
                        state = "playing" if gameover_selection == 0 else "title"
                elif state == "doubles_setup":
                    if direction:
                        doubles_cursor = (doubles_cursor + direction) % 4
                    if horizontal:
                        cycle_doubles_assignment(doubles_cursor, horizontal)
                    if data["confirm_edge"]:
                        p2_is_cpu = "2P" not in doubles_assignments
                        doubles_cpu_teams = [random.sample(CHARACTERS, 3) for _ in range(4)]
                        setup_player, setup_slot, setup_slots = 0, 0, [0, 0]
                        setup_ready = [False, False]
                        state = "setup"
                elif state == "room_menu":
                    if direction:
                        room_menu_selection = (room_menu_selection + direction) % 2
                    if data["confirm_edge"]:
                        room_action = "create" if room_menu_selection == 0 else "join"
                        if room_action == "create":
                            setup_player, setup_slot, setup_slots = 0, 0, [0, 0]
                            setup_ready = [False, False]
                            state = "setup"
                        else:
                            room_code = ""
                            state = "room_code"
                elif state == "room_lobby":
                    if data["skill_edges"][2]:
                        back_to_title()
                    elif online_client and online_client.roster and direction:
                        lobby_cursor = (lobby_cursor + direction) % len(online_client.roster)
                    elif data["confirm_edge"]:
                        toggle_lobby_selection()
                    elif data["skill_edges"][0]:
                        start_lobby_match()
                elif state == "setup":
                    if player_index == 1 and (online_mode or p2_is_cpu):
                        continue
                    edit_player = (setup_player if player_index == 0 and not online_mode and not p2_is_cpu
                                   and controllers.assignments[1] is None else player_index)
                    if direction or horizontal:
                        setup_ready[edit_player] = False
                        setup_slots[edit_player] = max(0, min(2, setup_slots[edit_player] + direction))
                        if horizontal:
                            cycle_character(edit_player, setup_slots[edit_player], horizontal)
                    if data["skill_edges"][0] and not online_mode and not p2_is_cpu and controllers.assignments[1] is None:
                        setup_player = 1 - setup_player
                    elif data["confirm_edge"]:
                        setup_ready[edit_player] = team_is_valid(teams[edit_player])
                        if setup_ready[edit_player] and (online_mode or p2_is_cpu or all(setup_ready)):
                            if online_mode:
                                start_online()
                            else:
                                p1, p2, ball = create_game()
                                winner = None
                                show_help_in_game = False
                                state = "playing"
                    setup_slot = setup_slots[setup_player]
                elif state == "title":
                    if data["skill_edges"][2]:
                        online_mode = not online_mode
                        online_message = ""
                    if data["skill_edges"][0] and not online_mode:
                        if not fixed_mode and not doubles_mode:
                            fixed_mode = True
                        elif fixed_mode:
                            fixed_mode, doubles_mode = False, True
                        else:
                            doubles_mode = False
                    if data["skill_edges"][1]:
                        p2_is_cpu = not p2_is_cpu
                    if data["confirm_edge"]:
                        if online_mode:
                            room_menu_selection = 0
                            lobby_selection.clear()
                            state = "room_menu"
                        elif doubles_mode:
                            doubles_cursor = 0
                            state = "doubles_setup"
                        elif fixed_mode:
                            if p2_is_cpu:
                                cpu_team = random.sample(CHARACTERS, 3)
                            setup_player, setup_slot, setup_slots = 0, 0, [0, 0]
                            setup_ready = [False, False]
                            state = "setup"
                        else:
                            p1, p2, ball = create_game()
                            winner = None
                            show_help_in_game = False
                            state = "playing"
                elif state == "playing" and not show_help_in_game and online_client is None:
                    player = (next((p for p in (p1, p2, *extra_players) if p.control_id == player_index + 1), None)
                              if doubles_mode else (p1 if player_index == 0 else p2))
                    if player is not None and not player.is_cpu:
                        for idx, pressed in enumerate(controller_skill_edges(data)):
                            if pressed:
                                player.use_skill(idx, ball)
                if state != original_state:
                    break

        mouse_canvas_pos = None
        if state == "playing" and not show_help_in_game and pygame.mouse.get_pressed()[0]:
            display_width, display_height = pygame.display.get_surface().get_size()
            if display_width > 0 and display_height > 0:
                mouse_scale = min(display_width / WIDTH, display_height / HEIGHT)
                mouse_width = round(WIDTH * mouse_scale)
                mouse_height = round(HEIGHT * mouse_scale)
                mouse_left = (display_width - mouse_width) / 2
                mouse_top = (display_height - mouse_height) / 2
                mouse_x, mouse_y = pygame.mouse.get_pos()
                mouse_canvas_pos = (
                    (mouse_x - mouse_left) / mouse_scale,
                    (mouse_y - mouse_top) / mouse_scale,
                )

        if state in ("title", "setup", "doubles_setup", "connecting", "room_menu", "room_code", "room_lobby"):
            set_game_canvas(False)
        elif state in ("playing", "paused", "gameover"):
            set_game_canvas(doubles_mode and online_client is None and len(extra_players) == 2)

        if online_client is not None:
            try:
                packet = online_client.poll()
                if packet and packet.get("type") == "status":
                    if packet.get("mode") != "fixed":
                        raise ValueError("Server does not support fixed skills; update server.py and main.py")
                    online_message = packet.get("message", "")
                    if online_client.phase == "lobby":
                        if state != "room_lobby":
                            lobby_selection.clear()
                        active_ids = {member.get("id") for member in online_client.roster}
                        lobby_selection[:] = [member_id for member_id in lobby_selection if member_id in active_ids]
                        lobby_cursor = min(lobby_cursor, max(0, len(online_client.roster) - 1))
                        state = "room_lobby"
                        winner = None
                    elif online_client.phase == "playing" and state in ("connecting", "room_lobby"):
                        lobby_selection.clear()
                        state = "playing"
                        winner = None
                elif packet and packet.get("type") == "error":
                    online_message = packet.get("message", "Online error")
                    if state != "room_lobby":
                        back_to_title()
                elif packet and packet.get("type") == "snapshot":
                    snapshot = packet.get("state", {})
                    if (isinstance(snapshot, dict) and isinstance(snapshot.get("players"), list)
                            and len(snapshot["players"]) == 2 and isinstance(snapshot.get("ball"), dict)):
                        if snapshot.get("mode") != "fixed":
                            raise ValueError("Server does not support fixed skills; update server.py and main.py")
                        online_stock_limit = max(1, min(MAX_SMASH_STOCK, int(snapshot.get("max_smash_stock", 1))))
                        old_curve = ball.curve_rate
                        apply_online_snapshot((p1, p2), ball, snapshot)
                        if online_client.pid in (1, 2):
                            local_player = p1 if online_client.pid == 1 else p2
                            for _, input_x, input_y, input_dt in online_client.pending_inputs:
                                predict_online_player(local_player, (input_x, input_y), input_dt)
                        if "spin_elapsed" not in snapshot["ball"] and (not ball.curve_rate or not old_curve):
                            ball.spin_elapsed = 0.0
                        match_elapsed = ball.elapsed
                        online_message = ""
                        if state in ("connecting", "room_lobby"):
                            lobby_selection.clear()
                            state = "playing"
                            winner = None
                        if snapshot.get("winner") and state in ("playing", "paused"):
                            winner = snapshot["winner"]
                            gameover_selection = 0
                            state = "gameover"
                if online_client is not None:
                    if state in ("connecting", "room_lobby") and time.monotonic() - online_client.last_received > 5.0:
                        online_message = "Server not responding. Check address and UDP port."
                    elif state in ("playing", "paused") and time.monotonic() - online_client.last_received > 5.0:
                        winner = "Server disconnected"
                        gameover_selection = 1
                        state = "gameover"
                    ball.spin_elapsed += dt if ball.curve_rate else 0.0
                    if state == "playing":
                        if online_client.role == "player":
                            keys = pygame.key.get_pressed()
                            move = (float(keys[pygame.K_d] - keys[pygame.K_a]) + sticks[0][0],
                                    float(keys[pygame.K_s] - keys[pygame.K_w]) + sticks[0][1])
                            local_player = p1 if online_client.pid == 1 else p2
                            mouse_controlled = mouse_canvas_pos is not None
                            if mouse_controlled:
                                move = mouse_move_input((local_player.x, local_player.y), mouse_canvas_pos)
                            else:
                                length = math.hypot(*move)
                                if length > 1.0:
                                    move = (move[0] / length, move[1] / length)
                            skills = [i for i, key in enumerate((pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)) if keys[key]]
                            local_controller = inputs.get(controllers.assignments[0])
                            if local_controller:
                                skills.extend(i for i, down in enumerate(local_controller["skills"]) if down)
                                if local_controller["confirm"]:
                                    skills.append(3)
                            online_client.send_input(move, skills, dt)
                            predict_online_player(local_player, move, dt)
                        else:
                            online_client.send_input((0, 0), [], dt)
                    elif state != "gameover" or winner in ("1P WIN!", "2P WIN!"):
                        online_client.send_input((0, 0), [], dt)
            except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
                online_message = f"Connection error: {exc}"
                leave_online()
                state = "title"

        if state == "playing" and not show_help_in_game and online_client is None:
            match_elapsed += dt
            keys = pygame.key.get_pressed()
            if doubles_mode:
                p1.update_shields(dt)
                p2.update_shields(dt)
                for player in (p1, p2, *extra_players):
                    player_stick = sticks[player.control_id - 1] if player.control_id else (0.0, 0.0)
                    mouse_move = (mouse_move_input((player.x, player.y), mouse_canvas_pos)
                                  if mouse_canvas_pos is not None and player.control_id == 1 else None)
                    player.update(dt, keys, ball, player_stick, move_override=mouse_move)
            else:
                mouse_move = (mouse_move_input((p1.x, p1.y), mouse_canvas_pos)
                              if mouse_canvas_pos is not None else None)
                p1.update(dt, keys, ball, sticks[0], move_override=mouse_move)
                p2.update(dt, keys, ball, sticks[1])
            ball.update(dt, p1, p2, extra_players)

            if p1.hp <= 0:
                winner = "RED TEAM WIN!" if doubles_mode else "2P (CPU) WIN!" if p2.is_cpu else "2P WIN!"
                gameover_selection = 0
                state = "gameover"
            elif p2.hp <= 0:
                winner = "BLUE TEAM WIN!" if doubles_mode else "1P WIN!"
                gameover_selection = 0
                state = "gameover"

        # ==========================================
        # 描画処理
        # ==========================================
        screen.fill(BLACK)

        pygame.draw.rect(screen, DARK_GRAY, (FIELD_LEFT, FIELD_TOP, FIELD_RIGHT - FIELD_LEFT, FIELD_BOTTOM - FIELD_TOP))
        pygame.draw.rect(screen, WHITE, (FIELD_LEFT, FIELD_TOP, FIELD_RIGHT - FIELD_LEFT, FIELD_BOTTOM - FIELD_TOP), 2)
        for x in (LEFT_MOVE_LIMIT, RIGHT_MOVE_LIMIT):
            pygame.draw.line(screen, GRAY, (x, FIELD_TOP), (x, FIELD_BOTTOM), 2)

        pygame.draw.rect(screen, BLUE, (FIELD_LEFT - 18, FIELD_TOP, 18, FIELD_BOTTOM - FIELD_TOP))
        pygame.draw.rect(screen, RED, (FIELD_RIGHT, FIELD_TOP, 18, FIELD_BOTTOM - FIELD_TOP))

        for p in (p1, p2, *extra_players):
            pos = (int(p.x), int(p.y))
            draw_special_effect(screen, p, match_elapsed)
            if p.dash_timer > 0:
                trail = pygame.Surface((p.core_radius * 2 + 4, p.core_radius * 2 + 4), pygame.SRCALPHA)
                for distance, alpha in ((32, 35), (20, 65), (9, 95)):
                    trail.fill((0, 0, 0, 0))
                    pygame.draw.circle(trail, (*p.color, alpha), (p.core_radius + 2, p.core_radius + 2), p.core_radius)
                    trail_x = pos[0] - p.dash_direction[0] * distance - p.core_radius - 2
                    trail_y = pos[1] - p.dash_direction[1] * distance - p.core_radius - 2
                    screen.blit(trail, (round(trail_x), round(trail_y)))
            aura = pygame.Surface((p.radius * 2 + 2, p.radius * 2 + 2), pygame.SRCALPHA)
            aura_color = GRAY if p.is_broken else p.color
            pygame.draw.circle(aura, (*aura_color, 105), (p.radius + 1, p.radius + 1), p.radius)
            pygame.draw.circle(aura, (*aura_color, 245), (p.radius + 1, p.radius + 1), p.radius, 1)
            screen.blit(aura, (pos[0] - p.radius - 1, pos[1] - p.radius - 1))
            if p.img:
                rect = p.img.get_rect(center=pos)
                screen.blit(p.img, rect)
            else:
                draw_col = GRAY if p.is_broken else p.color
                pygame.draw.circle(screen, draw_col, pos, p.core_radius)
                pygame.draw.circle(screen, WHITE, pos, p.core_radius, 2)

            if doubles_mode and not online_mode:
                role = doubles_player_label(p)
                label = font_s.render(role, True, WHITE)
                screen.blit(label, label.get_rect(center=(pos[0], pos[1] - p.radius - 14)))
                draw_doubles_stamina(screen, p)

            if p.is_broken:
                txt = font_s.render(f"BREAK {p.break_timer:.1f}s", True, YELLOW)
                screen.blit(txt, (pos[0] - txt.get_width() // 2, pos[1] - 45))
            else:
                if p.power_timer > 0:
                    pygame.draw.circle(screen, RED, pos, p.radius + 5, 2)
                if p.speed_timer > 0:
                    pygame.draw.circle(screen, CYAN, pos, p.radius + 9, 2)

        b_pos = (int(ball.x), int(ball.y))
        draw_power_ball_effect(screen, ball, (p1, p2, *extra_players), match_elapsed)
        if ball.curve_rate:
            # Two rotating streaks and arrowheads show spin without recoloring the ball.
            direction = 1 if ball.curve_rate > 0 else -1
            intensity = min(1.0, abs(ball.curve_rate) / 0.9)
            phase = direction * ball.spin_elapsed * (4.0 + 5.0 * intensity)
            orbit = ball.radius + 12
            margin = orbit + 12
            effect = pygame.Surface((margin * 2 + 1, margin * 2 + 1), pygame.SRCALPHA)
            for streak in range(2):
                head_angle = phase + streak * math.pi
                for segment in range(10):
                    start_angle = head_angle - direction * (10 - segment) * 0.12
                    end_angle = head_angle - direction * (9 - segment) * 0.12
                    start = (round(margin + orbit * math.cos(start_angle)),
                             round(margin + orbit * math.sin(start_angle)))
                    end = (round(margin + orbit * math.cos(end_angle)),
                           round(margin + orbit * math.sin(end_angle)))
                    alpha = int((35 + segment * 19) * (0.55 + 0.45 * intensity))
                    pygame.draw.line(effect, (150, 230, 255, alpha), start, end, 2 + int(intensity > 0.55))
                head = (margin + orbit * math.cos(head_angle), margin + orbit * math.sin(head_angle))
                tangent = (-math.sin(head_angle) * direction, math.cos(head_angle) * direction)
                normal = (math.cos(head_angle), math.sin(head_angle))
                tip = (head[0] + tangent[0] * 5, head[1] + tangent[1] * 5)
                for side in (-1, 1):
                    wing = (head[0] - tangent[0] * 3 + normal[0] * side * 4,
                            head[1] - tangent[1] * 3 + normal[1] * side * 4)
                    pygame.draw.line(effect, (225, 250, 255, 230), tip, wing, 2)
            screen.blit(effect, (b_pos[0] - margin, b_pos[1] - margin))
        if ball.is_smashed:
            if ball.smash_img:
                rect = ball.smash_img.get_rect(center=b_pos)
                screen.blit(ball.smash_img, rect)
            elif ball.img:
                rect = ball.img.get_rect(center=b_pos)
                screen.blit(ball.img, rect)
                pygame.draw.circle(screen, RED, b_pos, ball.radius + 4, 3)
            else:
                pygame.draw.circle(screen, YELLOW, b_pos, ball.radius)
                pygame.draw.circle(screen, RED, b_pos, ball.radius + 4, 3)
        else:
            if ball.img:
                rect = ball.img.get_rect(center=b_pos)
                screen.blit(ball.img, rect)
            else:
                pygame.draw.circle(screen, WHITE, b_pos, ball.radius)

        # 上部UI
        def draw_player_hud(p, base_x, align_right=False):
            bar_w = 260
            bx = base_x - bar_w if align_right else base_x
            total_hp = draw_health_bar(screen, p, bx, 18, bar_w, 22)
            is_doubles_hud = doubles_mode and online_client is None and len(extra_players) == 2
            label = ("BLUE" if p.side == 1 else "RED") if is_doubles_hud else f"{p.pid}P(CPU)" if p.is_cpu else f"{p.pid}P"
            stat = f"{label} HP: {math.ceil(total_hp)}/{MAX_HP}"
            if p.shield_amount > 0:
                stat += f" (+{math.ceil(p.shield_amount)})"
            if not is_doubles_hud:
                stat += f"  ATK: {p.current_atk}"
            hp_txt = font_s.render(stat, True, WHITE)
            screen.blit(hp_txt, (bx, 19))

            if is_doubles_hud:
                teammate = extra_players[0] if p.side == 1 else extra_players[1]
                draw_doubles_sp_gauge(screen, p, bx, font_s)
                draw_doubles_sp_gauge(screen, teammate, bx + 138, font_s)
                return

            st_ratio = p.stamina / MAX_STAMINA
            pygame.draw.rect(screen, DARK_GRAY, (bx, 46, bar_w, 16))
            pygame.draw.rect(screen, YELLOW if p.is_broken else CYAN, (bx, 46, int(bar_w * st_ratio), 16))
            st_txt = font_s.render(f"ST: {int(p.stamina)}/{int(MAX_STAMINA)}", True, WHITE)
            screen.blit(st_txt, (bx, 45))

            stock_limit = online_stock_limit if online_client is not None else MAX_SMASH_STOCK
            status_str = f"SP: {int(p.sp % MAX_SP) if p.sp < MAX_SP * stock_limit else int(MAX_SP)}/{int(MAX_SP)}"
            if not p.fixed_team:
                status_str += f"  Deck: {len(p.deck)}"
            info_txt = font_s.render(status_str, True, YELLOW if p.sp >= MAX_SP else WHITE)
            screen.blit(info_txt, (bx, 70))

        draw_player_hud(p1, FIELD_LEFT, align_right=False)
        draw_player_hud(p2, FIELD_RIGHT, align_right=True)

        if online_client is not None and online_client.pid in (1, 2):
            online_label = font_s.render(f"ONLINE  /  YOU: {online_client.pid}P", True, CYAN)
            screen.blit(online_label, online_label.get_rect(center=(CENTER_X, 86)))

        if state in ("playing", "paused", "gameover"):
            elapsed_seconds = int(match_elapsed)
            timer_bg = pygame.Rect(CENTER_X - 88, 5, 176, 52)
            pygame.draw.rect(screen, PANEL_BG, timer_bg, border_radius=9)
            pygame.draw.rect(screen, CYAN, timer_bg, 2, border_radius=9)
            timer_txt = font_l.render(f"{elapsed_seconds}s", True, WHITE)
            screen.blit(timer_txt, timer_txt.get_rect(center=timer_bg.center))

        if state == "playing":
            if online_client is not None and online_client.role == "spectator":
                opponents = [member.get("name", "") for member in online_client.roster
                             if member.get("in_match")]
                if len(opponents) == 2:
                    matchup = " vs ".join(opponents)
                    hint_str = (f"観戦中: {matchup} / [ESC] ルーム退出" if use_jp
                                else f"Watching: {matchup} / [ESC] Leave room")
                else:
                    hint_str = "観戦中 / [ESC] ルーム退出" if use_jp else "SPECTATING / [ESC] Leave room"
            else:
                hint_str = "[SPACE] ポーズ・遊び方 / [ESC] タイトル" if use_jp else "[SPACE] Pause / [ESC] Title"
            hint = font_s.render(hint_str, True, GRAY)
            screen.blit(hint, (CENTER_X - hint.get_width() // 2, 66))

        # 下部UI（スキルスロット4枠）
        key_labels_1p = ["1", "2", "3", "4/R2/A"]
        key_labels_2p = ["7", "8", "9", "0/R2/A"]
        if online_client is not None and online_client.pid == 2:
            key_labels_2p = key_labels_1p

        def draw_slots(p, start_x, labels):
            card_w, card_h = 110, 85
            gap = 12
            y = FIELD_BOTTOM + 22
            for i in range(4):
                x = start_x + i * (card_w + gap)
                sk = p.slots[i]
                cd = p.slot_cooldowns[i] if p.fixed_team and i < 3 else p.skill_cooldown

                if sk and card_imgs.get(sk):
                    screen.blit(card_imgs[sk], (x, y))
                else:
                    col = SKILL_COLORS.get(sk, GRAY)
                    pygame.draw.rect(screen, col, (x, y, card_w, card_h), border_radius=8)

                if sk == "Smash Ball":
                    dark_height = int(card_h * (1.0 - min(1.0, p.sp / MAX_SP)))
                    if dark_height > 0:
                        overlay = pygame.Surface((card_w, dark_height), pygame.SRCALPHA)
                        overlay.fill((0, 0, 0, 200))
                        screen.blit(overlay, (x, y))
                    if p.sp_flash_timer > 0:
                        flash = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
                        alpha = int(210 * p.sp_flash_timer / SP_READY_FLASH_DURATION)
                        flash.fill((255, 255, 255, alpha))
                        screen.blit(flash, (x, y))

                pygame.draw.rect(screen, WHITE, (x, y, card_w, card_h), 2, border_radius=8)

                label_color = WHITE if sk == "Smash Ball" and p.sp < MAX_SP else BLACK
                k_txt = font_s.render(f"[{labels[i]}]", True, label_color)
                screen.blit(k_txt, (x + 6, y + 4))
                n_txt = font_s.render(sk if sk else "-", True, label_color)
                screen.blit(n_txt, (x + 8, y + 32))

                if p.fixed_team and i < 3:
                    role = font_s.render("SPECIAL" if i == 2 else f"BASIC {p.basic_uses_label(i)}", True, BLACK)
                    screen.blit(role, (x + 8, y + 59))
                if sk == "Smash Ball":
                    for stock in range(online_stock_limit if online_client is not None else MAX_SMASH_STOCK):
                        center = (x + 23 + stock * 27, y + 66)
                        points = [(center[0], center[1] - 8), (center[0] + 8, center[1]),
                                  (center[0], center[1] + 8), (center[0] - 8, center[1])]
                        pygame.draw.polygon(screen, YELLOW if p.sp >= (stock + 1) * MAX_SP else GRAY, points)
                        pygame.draw.polygon(screen, WHITE, points, 1)

                exhausted = p.fixed_team and i < 2 and not p.has_basic_uses(i)
                if (cd > 0 and sk != "Smash Ball") or exhausted:
                    overlay = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
                    overlay.fill((0, 0, 0, 170))
                    screen.blit(overlay, (x, y))
                    cd_txt = font_m.render("OUT" if exhausted else f"{cd:.1f}s", True, WHITE)
                    screen.blit(cd_txt, (x + card_w // 2 - cd_txt.get_width() // 2, y + 28))

        if doubles_mode and online_client is None and len(extra_players) == 2:
            def draw_doubles_slots(player, x, y):
                role = doubles_player_label(player)
                label = font_s.render(role, True, WHITE)
                screen.blit(label, (x, y + 3))
                keys = key_labels_1p if player.control_id == 1 else key_labels_2p
                for index, skill in enumerate(player.slots[:3]):
                    rect = pygame.Rect(x + 52 + index * 95, y, 90, 48)
                    pygame.draw.rect(screen, SKILL_COLORS.get(skill, GRAY), rect, border_radius=5)
                    pygame.draw.rect(screen, WHITE, rect, 2, border_radius=5)
                    text_color = BLACK
                    role_text = "SPECIAL" if index == 2 else f"BASIC {player.basic_uses_label(index)}"
                    top = (f"[{keys[index]}] " if player.control_id else "") + role_text
                    key = font_s.render(top, True, text_color)
                    screen.blit(key, (rect.x + 4, rect.y + 2))
                    text = font_s.render(skill, True, text_color)
                    screen.blit(text, (rect.x + 4, rect.y + 24))
                    cooldown = player.slot_cooldowns[index]
                    exhausted = index < 2 and not player.has_basic_uses(index)
                    if cooldown > 0 or exhausted:
                        shade = pygame.Surface(rect.size, pygame.SRCALPHA)
                        shade.fill((0, 0, 0, 170))
                        screen.blit(shade, rect.topleft)
                        cd_text = font_m.render("OUT" if exhausted else f"{cooldown:.1f}s", True, WHITE)
                        screen.blit(cd_text, cd_text.get_rect(center=rect.center))
            draw_doubles_slots(p1, FIELD_LEFT, FIELD_BOTTOM + 5)
            draw_doubles_slots(extra_players[0], FIELD_LEFT, FIELD_BOTTOM + 60)
            draw_doubles_slots(p2, 665, FIELD_BOTTOM + 5)
            draw_doubles_slots(extra_players[1], 665, FIELD_BOTTOM + 60)
        else:
            draw_slots(p1, FIELD_LEFT, key_labels_1p)
            draw_slots(p2, FIELD_RIGHT - (110 * 4 + 12 * 3), key_labels_2p)

        # ==========================================
        # オーバーレイ（タイトル / 試合中ポーズ / 決着）
        # ==========================================
        if state == "title":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 195))
            screen.blit(overlay, (0, 0))

            title_txt = font_l.render("AIR HOCKEY SKILL BATTLE", True, WHITE)
            if use_jp:
                mode_str = (f"オンライン対戦: {server_address}" if online_mode else
                            "2Pモード: [ CPU対戦 ] （Cキーで対人切替）" if p2_is_cpu else "2Pモード: [ 対人戦 (IJKL / 7890) ] （CキーでCPU切替）")
                start_str = "▶ [SPACE]・[ENTER] または コントローラーの下ボタンで開始！"
            else:
                mode_str = (f"ONLINE: {server_address}" if online_mode else
                            "2P Mode: [ CPU ]  (Press C to toggle)" if p2_is_cpu else "2P Mode: [ HUMAN (IJKL / 7890) ]  (Press C to toggle)")
                start_str = "Press [SPACE], [ENTER] or the bottom controller button to START!"

            mode_txt = font_m.render(mode_str, True, CYAN if p2_is_cpu else RED)
            start_txt = font_m.render(start_str, True, YELLOW)

            screen.blit(title_txt, (CENTER_X - title_txt.get_width() // 2, 55))
            screen.blit(mode_txt, (CENTER_X - mode_txt.get_width() // 2, 125))
            screen.blit(start_txt, (CENTER_X - start_txt.get_width() // 2, 175))

            skill_mode = ("固定ダブルス" if doubles_mode else "固定スキル" if fixed_mode else "カード") if use_jp else ("FIXED DOUBLES" if doubles_mode else "FIXED SKILLS" if fixed_mode else "CARDS")
            mode_hint = ("ONLINE FIXED SKILLS  [O / B: LOCAL]" if online_mode else
                         f"MODE: {skill_mode}   [M / X]  [Y] CPU / 2P   [O / B: ONLINE]")
            mode_label = font_m.render(mode_hint, True, CYAN)
            screen.blit(mode_label, mode_label.get_rect(center=(CENTER_X, 225)))

            if online_mode:
                online_lines = (["オンライン対戦は固定スキルモードで行います。",
                                 "ルームコードで参加。最大8人が同じルームで遊べます。",
                                 "作成者が対戦する2人を選択し、他の人は観戦します。",
                                 "接続先は --server または SMASH_SERVER で指定できます。",
                                 "1P・2Pのどちらも WASD / 1〜4 またはコントローラーで操作します。"] if use_jp else
                                ["Online matches use fixed-skill mode.",
                                 "Up to 8 players can join a room by its code.",
                                 "The creator picks two players; others spectate.",
                                 "Set the server with --server or SMASH_SERVER.",
                                 "Both players use WASD / 1-4 or a controller on their own PC."])
                for index, line in enumerate(online_lines):
                    label = font_m.render(line, True, WHITE)
                    screen.blit(label, label.get_rect(center=(CENTER_X, 315 + index * 42)))
            else:
                draw_howto_panel(screen, font_s, font_m, use_jp)
            if online_message:
                message = font_s.render(online_message, True, RED)
                screen.blit(message, message.get_rect(center=(CENTER_X, 670)))

        elif state == "room_menu":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 220))
            screen.blit(overlay, (0, 0))
            title = font_l.render("ONLINE ROOM", True, CYAN)
            screen.blit(title, title.get_rect(center=(CENTER_X, HEIGHT // 2 - 150)))
            choices = ("ルームを作成", "ルームコードで参加") if use_jp else ("Create a room", "Join with a room code")
            for index, label in enumerate(choices):
                rect = pygame.Rect(CENTER_X - 220, HEIGHT // 2 - 65 + index * 75, 440, 56)
                selected = index == room_menu_selection
                pygame.draw.rect(screen, (75, 95, 120) if selected else PANEL_BG, rect, border_radius=8)
                pygame.draw.rect(screen, CYAN if selected else GRAY, rect, 2, border_radius=8)
                text = font_m.render(label, True, WHITE)
                screen.blit(text, text.get_rect(center=rect.center))
            hint = "上下で選択 / Enter・下ボタンで決定 / Escで戻る" if use_jp else "Up/down to select / Enter or bottom button / Esc to back"
            text = font_s.render(hint, True, YELLOW)
            screen.blit(text, text.get_rect(center=(CENTER_X, HEIGHT // 2 + 125)))

        elif state == "room_code":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 220))
            screen.blit(overlay, (0, 0))
            title = font_l.render("JOIN ROOM", True, CYAN)
            screen.blit(title, title.get_rect(center=(CENTER_X, HEIGHT // 2 - 125)))
            prompt = "6文字のルームコードを入力" if use_jp else "Enter the 6-character room code"
            text = font_m.render(prompt, True, WHITE)
            screen.blit(text, text.get_rect(center=(CENTER_X, HEIGHT // 2 - 45)))
            code_text = font_l.render(room_code.ljust(6, "_"), True, YELLOW)
            screen.blit(code_text, code_text.get_rect(center=(CENTER_X, HEIGHT // 2 + 20)))
            hint = "英数字を入力 / Backspaceで修正 / Enterで決定 / Escで戻る" if use_jp else "Type the code / Backspace to edit / Enter to confirm / Esc to back"
            text = font_s.render(hint, True, WHITE)
            screen.blit(text, text.get_rect(center=(CENTER_X, HEIGHT // 2 + 105)))

        elif state == "room_lobby":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 220))
            screen.blit(overlay, (0, 0))
            title = font_l.render(f"ROOM {online_client.room_code}", True, CYAN)
            screen.blit(title, title.get_rect(center=(CENTER_X, 85)))
            if online_client.is_owner:
                hint = ("対戦する2人を選択し、Spaceで開始" if use_jp
                        else "Select two players, then press Space to start")
            else:
                hint = ("ルーム作成者が対戦する2人を選択しています" if use_jp
                        else "Waiting for the room creator to select players")
            text = font_m.render(hint, True, WHITE)
            screen.blit(text, text.get_rect(center=(CENTER_X, 135)))
            for index, member in enumerate(online_client.roster):
                rect = pygame.Rect(CENTER_X - 300, 175 + index * 45, 600, 38)
                selected = online_client.is_owner and index == lobby_cursor
                pygame.draw.rect(screen, (75, 95, 120) if selected else PANEL_BG, rect, border_radius=6)
                pygame.draw.rect(screen, CYAN if selected else GRAY, rect, 2, border_radius=6)
                labels = [member.get("name", f"Player {member.get('id', '?')}")]
                if member.get("id") == online_client.member_id:
                    labels.append("YOU" if not use_jp else "自分")
                if member.get("owner"):
                    labels.append("HOST" if not use_jp else "作成者")
                if member.get("id") in lobby_selection:
                    labels.append(f"P{lobby_selection.index(member.get('id')) + 1}")
                row = font_m.render("   ".join(labels), True, WHITE)
                screen.blit(row, row.get_rect(center=rect.center))
            if online_client.is_owner:
                controls = ("上下・左スティック: 選択 / Enter・A:指定 / Space・X:開始 / B:退出" if use_jp
                            else "Up/down or stick: select / Enter/A: toggle / Space/X: start / B: leave")
            else:
                controls = ("試合中は観戦できます。対戦開始までお待ちください。" if use_jp
                            else "You can spectate the match. Waiting for the next round.")
            text = font_s.render(controls, True, YELLOW)
            screen.blit(text, text.get_rect(center=(CENTER_X, 565)))
            if online_client.last_result:
                result = font_m.render(f"前回の結果: {online_client.last_result}" if use_jp
                                       else f"Last result: {online_client.last_result}", True, GREEN)
                screen.blit(result, result.get_rect(center=(CENTER_X, 610)))
            if online_message:
                status = font_s.render(online_message, True, WHITE)
                screen.blit(status, status.get_rect(center=(CENTER_X, 650)))

        elif state == "doubles_setup":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 225))
            screen.blit(overlay, (0, 0))
            heading = font_l.render("DOUBLES TEAM SETUP", True, WHITE)
            screen.blit(heading, heading.get_rect(center=(CENTER_X, 95)))
            for side, label in ((0, "BLUE TEAM"), (1, "RED TEAM")):
                text = font_m.render(label, True, BLUE if side == 0 else RED)
                screen.blit(text, text.get_rect(center=(330 + side * 540, 155)))
            for index, role in enumerate(doubles_assignments):
                side, row = divmod(index, 2)
                rect = pygame.Rect(100 + side * 540, 195 + row * 105, 460, 80)
                selected = index == doubles_cursor
                pygame.draw.rect(screen, (75, 95, 120) if selected else PANEL_BG, rect, border_radius=8)
                pygame.draw.rect(screen, CYAN if selected else GRAY, rect, 2, border_radius=8)
                text = font_m.render(f"{row + 1}  < {role} >", True, WHITE)
                screen.blit(text, text.get_rect(center=rect.center))
            hint = "上下: 枠  左右: 1P・2P・CPU  下ボタン: スキル編成へ" if use_jp else "Up/down: seat  Left/right: 1P, 2P or CPU  Bottom: skills"
            text = font_m.render(hint, True, YELLOW)
            screen.blit(text, text.get_rect(center=(CENTER_X, 465)))
            hint = "1Pは必須。2Pは0人または1人。" if use_jp else "1P is required; 2P is optional."
            text = font_s.render(hint, True, WHITE)
            screen.blit(text, text.get_rect(center=(CENTER_X, 510)))

        elif state == "connecting":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 220))
            screen.blit(overlay, (0, 0))
            title = font_l.render("ONLINE", True, CYAN)
            screen.blit(title, title.get_rect(center=(CENTER_X, HEIGHT // 2 - 95)))
            message = font_m.render(online_message or "Waiting for opponent...", True, WHITE)
            screen.blit(message, message.get_rect(center=(CENTER_X, HEIGHT // 2 - 15)))
            address = font_s.render(f"{server_address}   [ESC / Options: Back]", True, YELLOW)
            screen.blit(address, address.get_rect(center=(CENTER_X, HEIGHT // 2 + 35)))
            if online_client and online_client.room_code:
                room_label = (f"ルームコード: {online_client.room_code}" if use_jp
                              else f"Room code: {online_client.room_code}")
                room_text = font_m.render(room_label, True, YELLOW)
                screen.blit(room_text, room_text.get_rect(center=(CENTER_X, HEIGHT // 2 + 82)))

        elif state == "setup":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 225))
            screen.blit(overlay, (0, 0))
            heading = "固定スキル編成" if use_jp else "FIXED SKILL TEAM"
            heading_txt = font_l.render(heading, True, WHITE)
            screen.blit(heading_txt, heading_txt.get_rect(center=(CENTER_X, 100)))
            roles = ("基礎1 / 左ボタン", "基礎2 / 上ボタン", "特殊 / 右ボタン") if use_jp else ("BASIC 1 / LEFT", "BASIC 2 / TOP", "SPECIAL / RIGHT")
            descriptions = {
                "Power": ("ATK +10 / 4s", "ATK +20 & enemy ST drain / 4s"),
                "Rainbless": (f"HP +{BASIC_HEAL_AMOUNT} & shield for 2s", "HP +40 over 5s"),
                "Speed": (f"Dash / ST -{15 if doubles_mode and not online_mode else 10} / unlimited", "Speed x2 / 4s"),
                "Giant": ((f"ST +{DOUBLES_BASIC_STAMINA_RECOVERY:.1f}" if doubles_mode and not online_mode else "ST +12.5"), "Aura x3, ST cost -25%, instant regen / 4s"),
            }
            if use_jp:
                descriptions = {
                    "Power": ("攻撃力+10 / 4秒", "攻撃力+20・相手ST消費増 / 4秒"),
                    "Rainbless": (f"HPを{BASIC_HEAL_AMOUNT}回復＋2秒シールド", "5秒かけてHPを合計40回復"),
                    "Speed": (f"入力方向へダッシュ / ST-{15 if doubles_mode and not online_mode else 10} / 回数無制限", "速度2倍 / 4秒（Break解除なし）"),
                    "Giant": ((f"STを約{DOUBLES_BASIC_STAMINA_RECOVERY:.1f}回復" if doubles_mode and not online_mode else "STを12.5回復"), "オーラ3倍・ST消費減・回復待ちなし / 4秒"),
                }
            single_setup = online_mode or p2_is_cpu
            for player_index in range(1 if single_setup else 2):
                panel_width = 640 if single_setup else 520
                panel_x = CENTER_X - 320 if single_setup else (50 if player_index == 0 else 630)
                valid = team_is_valid(teams[player_index])
                if not valid:
                    status = "重複あり・決定不可" if use_jp else "DUPLICATE - NOT READY"
                else:
                    status = ("決定済み" if setup_ready[player_index] else "選択中") if use_jp else ("READY" if setup_ready[player_index] else "SELECTING")
                status_color = RED if not valid else GREEN if setup_ready[player_index] else CYAN
                player_name = ("自分" if use_jp else "YOUR TEAM") if online_mode else f"{player_index + 1}P"
                player_txt = font_m.render(f"{player_name}   {status}", True, status_color)
                screen.blit(player_txt, player_txt.get_rect(center=(panel_x + panel_width // 2, 155)))
                for index, character in enumerate(teams[player_index]):
                    rect = pygame.Rect(panel_x, 195 + index * 100, panel_width, 85)
                    selected = index == setup_slots[player_index]
                    pygame.draw.rect(screen, (75, 95, 120) if selected else PANEL_BG, rect, border_radius=8)
                    duplicate = teams[player_index].count(character) > 1
                    pygame.draw.rect(screen, RED if duplicate else CYAN if selected else GRAY, rect, 2, border_radius=8)
                    label = font_m.render(f"{roles[index]}    < {character} >", True, WHITE)
                    screen.blit(label, (rect.x + 15, rect.y + 8))
                    detail = font_s.render(f"{descriptions[character][1 if index == 2 else 0]}   CD {FIXED_COOLDOWNS[index]:.0f}s", True, YELLOW)
                    screen.blit(detail, (rect.x + 15, rect.y + 48))
            if online_mode:
                instructions = "上下: 枠  左右: キャラ  下ボタン: 決定して接続" if use_jp else "Up/down: slot   Left/right: character   Bottom: connect"
            elif not p2_is_cpu:
                instructions = "各自のスティック: 編成  下ボタン: 決定  動かすと決定解除" if use_jp else "Each stick: select   Bottom: ready   Move to change"
            else:
                instructions = "上下: 枠  左右: キャラ  下ボタン: 開始" if use_jp else "Up/down: slot   Left/right: character   Bottom: start"
            text = font_m.render(instructions, True, WHITE)
            screen.blit(text, text.get_rect(center=(CENTER_X, 550)))
            if online_mode and online_message:
                message_text = font_s.render(online_message, True, RED)
                screen.blit(message_text, message_text.get_rect(center=(CENTER_X, 590)))
            elif doubles_mode and not online_mode:
                cpu_hint = ("CPUは自動編成 / 1P: WASD・1 / 2P: IJKL・7" if use_jp else "CPU: auto / 1P: WASD, 1 / 2P: IJKL, 7")
                cpu_label = font_s.render(cpu_hint, True, CYAN)
                screen.blit(cpu_label, cpu_label.get_rect(center=(CENTER_X, 590)))
            elif p2_is_cpu and not online_mode:
                cpu_label = font_s.render(f"CPU: {cpu_team[0]} / {cpu_team[1]} / {cpu_team[2]} (SPECIAL)", True, CYAN)
                screen.blit(cpu_label, cpu_label.get_rect(center=(CENTER_X, 590)))
            elif not online_mode:
                keyboard_hint = "キーボード: 1P WASD・1 / 2P IJKL・7　1台操作: 左ボタンで切替" if use_jp else "Keyboard: 1P WASD / 1, 2P IJKL / 7   One pad: X switches player"
                keyboard_text = font_s.render(keyboard_hint, True, WHITE)
                screen.blit(keyboard_text, keyboard_text.get_rect(center=(CENTER_X, 590)))
            cooldown_hint = "基礎スキルはクールタイムを共有" if use_jp else "Basic skills share a cooldown"
            cooldown_text = font_s.render(cooldown_hint, True, YELLOW)
            screen.blit(cooldown_text, cooldown_text.get_rect(center=(CENTER_X, 620)))

        elif state == "playing" and show_help_in_game:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 195))
            screen.blit(overlay, (0, 0))
            pause_str = "PAUSE - [SPACE] キーで試合に戻る" if use_jp else "PAUSED - Press [SPACE] to Resume"
            p_txt = font_l.render(pause_str, True, YELLOW)
            screen.blit(p_txt, (CENTER_X - p_txt.get_width() // 2, 130))
            draw_howto_panel(screen, font_s, font_m, use_jp)

        elif state == "options":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 220))
            screen.blit(overlay, (0, 0))
            title = font_l.render("OPTIONS", True, YELLOW)
            screen.blit(title, title.get_rect(center=(CENTER_X, HEIGHT // 2 - 130)))
            choices = ("戻る", "コントローラー接続") if use_jp else ("Back", "Controller connection")
            for index, label in enumerate(choices):
                rect = pygame.Rect(CENTER_X - 180, HEIGHT // 2 - 65 + index * 65, 360, 50)
                selected = index == options_selection
                pygame.draw.rect(screen, (85, 105, 135) if selected else PANEL_BG, rect, border_radius=8)
                pygame.draw.rect(screen, WHITE if selected else GRAY, rect, 2, border_radius=8)
                text = font_m.render(label, True, WHITE if selected else (170, 175, 185))
                screen.blit(text, text.get_rect(center=rect.center))

        elif state == "pairing":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 225))
            screen.blit(overlay, (0, 0))
            title = font_l.render("CONTROLLER CONNECTION", True, WHITE)
            screen.blit(title, title.get_rect(center=(CENTER_X, 180)))
            hint = "ホームボタンを1P、2Pの順に押してください" if use_jp else "Press Home on the 1P controller, then 2P"
            hint_text = font_m.render(hint, True, YELLOW)
            screen.blit(hint_text, hint_text.get_rect(center=(CENTER_X, 260)))
            fallback = "反応しない場合は下ボタンでも登録できます" if use_jp else "If Home is unavailable, use the bottom button"
            fallback_text = font_m.render(fallback, True, WHITE)
            screen.blit(fallback_text, fallback_text.get_rect(center=(CENTER_X, 300)))
            for index, device_id in enumerate(controllers.assignments):
                connected = device_id in controllers.devices
                status = ("登録済み" if connected else "待機中") if use_jp else ("CONNECTED" if connected else "WAITING")
                label = font_l.render(f"{index + 1}P: {status}", True, CYAN if connected else GRAY)
                screen.blit(label, label.get_rect(center=(CENTER_X, 380 + index * 65)))
            back = "Options / Enter: 戻る" if use_jp else "Options / Enter: Back"
            back_text = font_m.render(back, True, WHITE)
            screen.blit(back_text, back_text.get_rect(center=(CENTER_X, 550)))

        elif state == "paused":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 195))
            screen.blit(overlay, (0, 0))
            title = font_l.render("ONLINE MENU" if online_client is not None else "PAUSE", True, YELLOW)
            screen.blit(title, title.get_rect(center=(CENTER_X, HEIGHT // 2 - 170)))
            if online_client is not None:
                choices = ("試合に戻る", "切断してタイトルへ", "コントローラー接続") if use_jp else ("Return to match", "Disconnect", "Controller connection")
            else:
                choices = ("再開する", "対戦をやり直す", "選択画面に戻る", "コントローラー接続") if use_jp else ("Resume", "Restart match", "Back to title", "Controller connection")
            for index, label in enumerate(choices):
                rect = pygame.Rect(CENTER_X - 170, HEIGHT // 2 - 120 + index * 65, 340, 50)
                selected = index == pause_selection
                pygame.draw.rect(screen, (85, 105, 135) if selected else PANEL_BG, rect, border_radius=8)
                pygame.draw.rect(screen, WHITE if selected else GRAY, rect, 2, border_radius=8)
                text = font_m.render(label, True, WHITE if selected else (170, 175, 185))
                screen.blit(text, text.get_rect(center=rect.center))
            hint = (("オンラインではメニュー中も試合が進みます" if use_jp else "The online match continues while this menu is open") if online_client is not None else
                    ("左スティック上下: 選択 / 下ボタン: 決定 / Options: 再開" if use_jp else "Left stick: Select / Bottom button: Confirm / Options: Resume"))
            hint_txt = font_s.render(hint, True, WHITE)
            screen.blit(hint_txt, hint_txt.get_rect(center=(CENTER_X, HEIGHT // 2 + 165)))

        elif state == "gameover":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 180))
            screen.blit(overlay, (0, 0))

            w_txt = font_l.render(winner, True, YELLOW)
            screen.blit(w_txt, (CENTER_X - w_txt.get_width() // 2, HEIGHT // 2 - 105))
            if online_client is not None:
                if online_client.phase == "finished":
                    status = ("次の対戦相手はロビーで選択します" if use_jp
                              else "The room creator will select the next players")
                else:
                    status = ("サーバーとの接続が切れました。Escで退出" if use_jp
                              else "Server disconnected. Press Esc to leave")
                text = font_m.render(status, True, WHITE)
                screen.blit(text, text.get_rect(center=(CENTER_X, HEIGHT // 2 - 20)))
                hint = "Esc: ルームを退出" if use_jp else "Esc: Leave room"
            else:
                choices = ("再戦する", "選択画面に戻る") if use_jp else ("Rematch", "Back to title")
                for index, label in enumerate(choices):
                    rect = pygame.Rect(CENTER_X - 150, HEIGHT // 2 - 25 + index * 65, 300, 50)
                    selected = index == gameover_selection
                    pygame.draw.rect(screen, (85, 105, 135) if selected else PANEL_BG, rect, border_radius=8)
                    pygame.draw.rect(screen, WHITE if selected else GRAY, rect, 2, border_radius=8)
                    text = font_m.render(label, True, WHITE if selected else (170, 175, 185))
                    screen.blit(text, text.get_rect(center=rect.center))
                hint = "左スティック上下: 選択 / 下ボタン: 決定" if use_jp else "Left stick: Select / Bottom button: Confirm"
            hint_txt = font_s.render(hint, True, WHITE)
            screen.blit(hint_txt, hint_txt.get_rect(center=(CENTER_X, HEIGHT // 2 + 125)))

        display = pygame.display.get_surface()
        display_width, display_height = display.get_size()
        if display_width > 0 and display_height > 0:
            scale = min(display_width / WIDTH, display_height / HEIGHT)
            scaled_size = (max(1, round(WIDTH * scale)), max(1, round(HEIGHT * scale)))
            display.fill(BLACK)
            scaled_screen = pygame.transform.scale(screen, scaled_size)
            display.blit(scaled_screen, scaled_screen.get_rect(center=(display_width // 2, display_height // 2)))
            pygame.display.flip()
        await asyncio.sleep(0)

    leave_online()
    set_match_geometry(False)
    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
