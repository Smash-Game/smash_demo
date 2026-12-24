"""レート戦の状態スナップショットを圧縮して非同期保存する。"""
import os
import logging
import math
import queue
import sqlite3
import struct
import threading
import zlib
from pathlib import Path

import msgpack

from smash_demo.shared.model import serialize_ball_state, serialize_player_state
from .highlights import DEFAULT_HIGHLIGHTS

MAGIC = b'SMR1'
MAX_FILE = 64 * 1024 * 1024
MAX_DECODED = 256 * 1024 * 1024
ROOT = Path(__file__).resolve().parents[4] / '.local' / 'replays'
logger = logging.getLogger(__name__)

# Extra playback-only state. These fields supplement, but do not change, the
# network snapshot schema used by online play.
PLAYER_EXTRA = ('move_input', 'stamina_regen_delay', 'miko_last_sub',
                'grim_sub_blood_uses', 'booom_charge', 'booom_debuff_timer',
                'booom_forced_delay', 'booom_knockback_x', 'booom_knockback_y')
BALL_EXTRA = ('spin_distance', 'aura_timers', 'aura_locked', 'aura_slow',
              'aura_rearm', 'in_aura', 'rubbing', 'castle_damage_cooldowns',
              'booom_side', 'booom_basic_events', 'booom_remote_requested',
              'booom_contact_delay', 'poison_emit_at', 'poison_pending')
RUB_EXTRA = ('multiplier', 'start', 'target', 'elapsed', 'owner', 'peak')


class ReplayRecorder:
  """固定Tickのオンライン描画用状態を記録する。キュー満杯なら記録を中止する。"""
  def __init__(self, match_id, metadata, root=ROOT):
    self.root = Path(root)
    self.match_id = match_id
    self.queue = queue.Queue(maxsize=600)
    self.closed = threading.Event()
    self.failed = None
    self.complete = False
    self.previous = None
    self.tick_count = 0
    self.highlight_events = []
    self.rally_start = 0
    self.long_rally_marked = False
    self.fast_ball = False
    self.low_hp_seen = False
    self.queue.put_nowait(msgpack.packb({'header': metadata}, use_bin_type=True))
    self.thread = threading.Thread(target=self._write, daemon=True, name='replay-writer')
    self.thread.start()

  def capture(self, app):
    if self.closed.is_set() or self.failed:
      return
    try:
      players = (app.p1, app.p2)
      ball = app.ball
      current = {'hp': [p.hp for p in players], 'breaks': [p.break_timer > 0 for p in players],
                 'skills': [list(p.slot_cooldowns) for p in players],
                 'haste': [p.haste_rift is not None or p.haste_slash is not None for p in players],
                 'smash': ball.smash_owner, 'hits': ball.hit_count, 'glv': ball.game_level}
      events = []
      if self.previous is not None:
        previous = self.previous
        for i in range(2):
          if current['hp'][i] < previous['hp'][i]:
            events.append(['damage', i + 1])
            self.rally_start = self.tick_count
            self.long_rally_marked = False
          if current['hp'][i] > previous['hp'][i]:
            events.append(['heal', i + 1])
          if current['breaks'][i] and not previous['breaks'][i]:
            events.append(['break', i + 1])
            self.highlight_events.append((self.tick_count, 'break'))
          if current['hp'][i] <= 0 < previous['hp'][i]:
            events.append(['finish', i + 1])
          if current['haste'][i] and not previous['haste'][i]:
            events.append(['haste', i + 1])
          for slot, (before, after) in enumerate(zip(previous['skills'][i], current['skills'][i])):
            if after > before + 0.01:
              events.append(['skill', i + 1, slot])
        if current['smash'] is not None and current['smash'] != previous['smash']:
          events.append(['smash', current['smash']])
        if current['hits'] > previous['hits']:
          events.append(['hit', ball.last_touch_pid])
        if current['glv'] > previous['glv']:
          events.append(['glv', current['glv']])
          if current['glv'] >= DEFAULT_HIGHLIGHTS.high_glv and previous['glv'] < DEFAULT_HIGHLIGHTS.high_glv:
            self.highlight_events.append((self.tick_count, 'high_glv'))
      fast = math.hypot(ball.vx, ball.vy) >= DEFAULT_HIGHLIGHTS.fast_ball_speed
      if fast and not self.fast_ball:
        self.highlight_events.append((self.tick_count, 'fast_rally'))
      self.fast_ball = fast
      if (not self.long_rally_marked and
          self.tick_count - self.rally_start >= DEFAULT_HIGHLIGHTS.long_rally_seconds * DEFAULT_HIGHLIGHTS.tick_rate):
        self.highlight_events.append((self.tick_count, 'long_rally'))
        self.long_rally_marked = True
      self.low_hp_seen |= app.p1.hp <= app.p1.max_hp * DEFAULT_HIGHLIGHTS.low_hp_fraction
      if len(self.highlight_events) > 1000:
        self.highlight_events = self.highlight_events[-1000:]
      self.previous = current
      frame = {'players': [serialize_player_state(p) for p in players],
               'ball': serialize_ball_state(ball), 'time': app.match_elapsed,
               'player_extra': [{key: getattr(p, key) for key in PLAYER_EXTRA} for p in players],
               'ball_extra': {key: getattr(ball, key) for key in BALL_EXTRA},
               'rub': {key: getattr(ball.rub_speed, key) for key in RUB_EXTRA},
               'inputs': [list(p.move_input) for p in players],
               'input_edges': getattr(app, 'replay_edges', [[], []]), 'events': events}
      packet = msgpack.packb(frame, use_bin_type=True)
      self.queue.put_nowait(packet)
      app.replay_edges = [[], []]
      self.tick_count += 1
    except Exception as exc:
      logger.exception('Replay capture failed')
      self.failed = str(exc) or 'recording queue full'
      self.closed.set()

  def finish(self, complete=True):
    if not self.closed.is_set():
      self.complete = bool(complete)
      self.closed.set()

  def mark_result(self, result, ball):
    tick = max(0, self.tick_count - 1)
    if result.get('perfect'):
      self.highlight_events.append((tick, 'perfect'))
    if result['won'] and getattr(ball, 'smash_owner', None) is not None:
      self.highlight_events.append((tick, 'smash_finish'))
    if result['won'] and self.low_hp_seen:
      self.highlight_events.append((tick, 'comeback'))
    if result['delta'] >= DEFAULT_HIGHLIGHTS.large_gain:
      self.highlight_events.append((tick, 'large_gain'))
    if result['streak'] >= DEFAULT_HIGHLIGHTS.high_streak:
      self.highlight_events.append((tick, 'high_streak'))
    if result.get('new_mr_record'):
      self.highlight_events.append((tick, 'mr_record'))
    if result.get('new_pr_record'):
      self.highlight_events.append((tick, 'pr_record'))

  def _write(self):
    temp = self.root / (self.match_id + '.tmp')
    target = self.root / (self.match_id + '.smr')
    try:
      self.root.mkdir(parents=True, exist_ok=True)
      compressor = zlib.compressobj(level=3, wbits=31)
      with temp.open('xb') as out:
        out.write(MAGIC)
        written = 0
        while not self.closed.is_set() or not self.queue.empty():
          try:
            packet = self.queue.get(timeout=0.05)
          except queue.Empty:
            continue
          out.write(compressor.compress(struct.pack('>I', len(packet)) + packet))
          written += 1
          if written % 120 == 0:
            out.write(compressor.flush(zlib.Z_SYNC_FLUSH))
            out.flush()
        end = msgpack.packb({'complete': self.complete and not self.failed}, use_bin_type=True)
        out.write(compressor.compress(struct.pack('>I', len(end)) + end))
        out.write(compressor.flush())
        out.flush()
        os.fsync(out.fileno())
      os.replace(temp, target)
    except Exception as exc:
      logger.exception('Replay write failed')
      self.failed = str(exc)


def load_replay(path):
  path = Path(path)
  if path.stat().st_size > MAX_FILE:
    raise ValueError('replay file is too large')
  raw = path.read_bytes()
  if not raw.startswith(MAGIC):
    raise ValueError('unsupported replay format')
  decoder = zlib.decompressobj(wbits=31)
  try:
    data = decoder.decompress(raw[len(MAGIC):], MAX_DECODED + 1)
  except zlib.error as exc:
    raise ValueError('corrupt replay') from exc
  if len(data) > MAX_DECODED or not decoder.eof or decoder.unused_data:
    raise ValueError('incomplete or oversized replay')
  packets = []
  offset = 0
  while offset < len(data):
    if offset + 4 > len(data):
      raise ValueError('truncated replay')
    length = struct.unpack_from('>I', data, offset)[0]
    offset += 4
    if length > len(data) - offset:
      raise ValueError('truncated replay')
    try:
      packets.append(msgpack.unpackb(data[offset:offset + length], raw=False, strict_map_key=False))
    except (ValueError, msgpack.UnpackException) as exc:
      raise ValueError('invalid replay frame') from exc
    offset += length
  if (len(packets) < 3 or not isinstance(packets[0], dict) or 'header' not in packets[0]
      or not isinstance(packets[-1], dict) or type(packets[-1].get('complete')) is not bool):
    raise ValueError('invalid replay structure')
  return packets[0]['header'], packets[1:-1], packets[-1]['complete']


def recover_incomplete(match_id, root=ROOT):
  """中断された一時ストリームの完全なフレームだけを未完了リプレイへ保存する。"""
  import uuid
  if str(uuid.UUID(match_id)) != match_id:
    raise ValueError('invalid replay ID')
  root = Path(root)
  partial = root / (match_id + '.tmp')
  target = root / (match_id + '.smr')
  if target.exists() or not partial.exists():
    return False
  if partial.stat().st_size > MAX_FILE:
    raise ValueError('partial replay is too large')
  raw = partial.read_bytes()
  if not raw.startswith(MAGIC):
    raise ValueError('invalid partial replay')
  decoder = zlib.decompressobj(wbits=31)
  try:
    data = decoder.decompress(raw[len(MAGIC):], MAX_DECODED + 1)
  except zlib.error as exc:
    raise ValueError('corrupt partial replay') from exc
  if len(data) > MAX_DECODED:
    raise ValueError('partial replay is too large')
  packets = []
  offset = 0
  while offset + 4 <= len(data):
    length = struct.unpack_from('>I', data, offset)[0]
    offset += 4
    if length > len(data) - offset:
      break
    try:
      packet = msgpack.unpackb(data[offset:offset + length], raw=False, strict_map_key=False)
    except (ValueError, msgpack.UnpackException):
      break
    packets.append(packet)
    offset += length
  if len(packets) < 2 or not isinstance(packets[0], dict) or 'header' not in packets[0]:
    raise ValueError('no complete frames to recover')
  header, frames = packets[0]['header'], packets[1:]
  if frames and isinstance(frames[-1], dict) and 'complete' in frames[-1]:
    frames = frames[:-1]
  validate_replay(header, frames, match_id)
  temp = root / (match_id + '.recovery-' + uuid.uuid4().hex)
  try:
    compressor = zlib.compressobj(level=3, wbits=31)
    with temp.open('xb') as out:
      out.write(MAGIC)
      for packet in [packets[0], *frames, {'complete': False}]:
        encoded = msgpack.packb(packet, use_bin_type=True)
        out.write(compressor.compress(struct.pack('>I', len(encoded)) + encoded))
      out.write(compressor.flush())
      out.flush()
      os.fsync(out.fileno())
    # Hard-link creation is atomic and does not overwrite a concurrently saved replay.
    os.link(temp, target)
    return True
  finally:
    temp.unlink(missing_ok=True)


def validate_replay(header, frames, match_id):
  """再生やインポート前にバージョンと必要なフレーム形状を確認する。"""
  from smash_demo.shared.rules import team_is_valid
  from smash_demo.shared.model import ONLINE_PLAYER_STATE_FIELDS
  if not isinstance(header, dict):
    raise ValueError('incompatible replay header')
  team, opponent = header.get('team'), header.get('opponent')
  if (type(header.get('version')) is not int or header['version'] != 1 or header.get('match_id') != match_id
      or header.get('tick_rate') != 60 or not isinstance(team, list) or not isinstance(opponent, list)
      or any(not isinstance(name, str) for name in team + opponent)
      or not team_is_valid(team) or not team_is_valid(opponent)
      or type(header.get('cpu_level')) is not int or header['cpu_level'] not in range(1, 6)
      or not frames):
    raise ValueError('incompatible replay header')
  def tree(value, depth=0):
    if depth > 8:
      raise ValueError('replay data nesting exceeds limit')
    if value is None or type(value) is bool:
      return
    if type(value) in (float, int):
      if not math.isfinite(value) or abs(value) > 1e12:
        raise ValueError('replay number is outside supported range')
      return
    if isinstance(value, str):
      if len(value) > 2048:
        raise ValueError('replay string is too long')
      return
    if isinstance(value, (list, dict)) and len(value) <= 4096:
      items = value.values() if isinstance(value, dict) else value
      for item in items:
        tree(item, depth + 1)
      if isinstance(value, dict) and any(type(key) not in (str, int) for key in value):
        raise ValueError('invalid replay map key')
      return
    raise ValueError('invalid replay data type')
  for frame in frames:
    if (not isinstance(frame, dict) or not isinstance(frame.get('players'), list)
        or len(frame['players']) != 2 or not isinstance(frame.get('ball'), dict)
        or type(frame.get('time')) not in (int, float)
        or any(not isinstance(p, list) or len(p) != len(ONLINE_PLAYER_STATE_FIELDS)
               for p in frame['players'])):
      raise ValueError('invalid replay frame')
    tree(frame)
    if not math.isfinite(frame['time']) or frame['time'] < 0:
      raise ValueError('invalid replay time')
    for index, player in enumerate(frame['players']):
      state = dict(zip(ONLINE_PLAYER_STATE_FIELDS, player))
      for key in ('x', 'y', 'vx', 'vy', 'hp', 'stamina', 'max_hp', 'radius', 'break_timer',
                  'power_timer', 'speed_timer', 'sp', 'sp_flash_timer', 'base_speed', 'attack_growth'):
        if type(state[key]) not in (float, int) or not math.isfinite(state[key]):
          raise ValueError('invalid player state')
      if state['fixed_team'] != header[('team', 'opponent')[index]]:
        raise ValueError('replay team does not match header')
      for key, size in (('slots', 4), ('slot_cooldowns', 3), ('miko_timers', 3), ('basic_uses', 2)):
        if not isinstance(state[key], list) or len(state[key]) != size:
          raise ValueError('invalid player state array')
      if not all(isinstance(item, str) for item in state['slots']):
        raise ValueError('invalid player skills')
    for key in ('x', 'y', 'vx', 'vy', 'elapsed', 'curve_rate'):
      value = frame['ball'].get(key)
      if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError('invalid ball state')
    if 'player_extra' in frame and (not isinstance(frame['player_extra'], list)
                                    or len(frame['player_extra']) != 2
                                    or any(not isinstance(item, dict) for item in frame['player_extra'])):
      raise ValueError('invalid replay player details')
    if any(key in frame and not isinstance(frame[key], dict) for key in ('ball_extra', 'rub')):
      raise ValueError('invalid replay ball details')
    if 'events' in frame and (not isinstance(frame['events'], list) or any(
        not isinstance(event, list) or not event or not isinstance(event[0], str) for event in frame['events'])):
      raise ValueError('invalid replay events')


def start_playback(app, match_id, pg, assets):
  """保存済み状態だけを再生し、シミュレーションや報酬を実行しない。"""
  from smash_demo.client.app.match_factory import create_match_entities
  from smash_demo.client.app.game_version import game_version
  root = getattr(app, 'replay_root', ROOT)
  header, frames, complete = load_replay(Path(root) / (match_id + '.smr'))
  validate_replay(header, frames, match_id)
  previous = {'fixed_mode': app.fixed_mode, 'doubles_mode': app.doubles_mode,
              'online_mode': app.online_mode, 'p2_is_cpu': app.p2_is_cpu,
              'menu_stage': app.menu_stage, 'teams': [list(team) for team in app.teams],
              'cpu_team': list(app.cpu_team), 'cpu_level': app.cpu_level}
  app.fixed_mode, app.doubles_mode, app.online_mode = True, False, False
  app.p2_is_cpu = True
  app.menu_stage = 'mode'
  app.teams[0] = list(header['team'])
  app.cpu_team = list(header['opponent'])
  app.cpu_level = header['cpu_level']
  create_match_entities(pg, app, assets)
  app.replay_playback = {'frames': frames, 'index': 0, 'position': 0.0,
                         'speed': 1.0, 'paused': False, 'complete': complete,
                         'match_id': match_id, 'start': 0, 'end': len(frames) - 1,
                         'clip_mark': None, 'clip_end': None, 'preview_end': None, 'drag_marker': None,
                         'show_hud': True, 'show_inputs': False,
                         'show_trajectory': False, 'show_details': False,
                         'event_filter': 'all',
                         'return_context': previous,
                         'markers': [(i, event[0]) for i, frame in enumerate(frames)
                                     for event in frame.get('events', []) if event]}
  recorded_version = header.get('game_version', 'unknown')
  if recorded_version != game_version():
    app.replay_playback['version_warning'] = f"RECORDED {recorded_version} / CURRENT {game_version()}"
  store = getattr(app, 'mastery_store', None)
  if store is not None:
    app.replay_playback['markers'].extend((row[0], 'highlight') for row in
        store.db.execute('SELECT tick FROM highlights WHERE match_id=?', (match_id,)))
    app.replay_playback['markers'].extend((row[0], 'clip') for row in
        store.db.execute('SELECT start_tick FROM clips WHERE match_id=?', (match_id,)))
  app.state = 'replay'
  apply_frame(app)


def apply_frame(app):
  from smash_demo.client.prediction.interpolator import apply_online_snapshot
  playback = app.replay_playback
  frame = playback['frames'][playback['index']]
  apply_online_snapshot((app.p1, app.p2), app.ball, frame)
  app.p2.is_cpu = True
  for player, values in zip((app.p1, app.p2), frame.get('player_extra', [])):
    for key in PLAYER_EXTRA:
      if key in values:
        setattr(player, key, values[key])
  for key in BALL_EXTRA:
    if key in frame.get('ball_extra', {}):
      setattr(app.ball, key, frame['ball_extra'][key])
  for key in RUB_EXTRA:
    if key in frame.get('rub', {}):
      setattr(app.ball.rub_speed, key, frame['rub'][key])
  app.match_elapsed = frame['time']


def advance(app, dt):
  playback = app.replay_playback
  if playback['paused']:
    return
  stop = playback['preview_end'] if playback['preview_end'] is not None else playback['end']
  playback['position'] = min(stop,
                             playback['position'] + max(0, dt) * 60 * playback['speed'])
  playback['index'] = int(playback['position'])
  if playback['index'] == stop:
    playback['paused'] = True
    playback['preview_end'] = None
  apply_frame(app)


def control(app, action):
  playback = app.replay_playback
  if action == 'back':
    if playback['clip_mark'] is not None:
      playback['clip_mark'] = playback['clip_end'] = playback['preview_end'] = None
      app.rating_error = 'クリップ編集をキャンセルしました'
      return
    from smash_demo.client.app.mypage import refresh_snapshot
    for key, value in playback['return_context'].items():
      setattr(app, key, value)
    refresh_snapshot(app)
    app.state = 'mypage'
    app.replay_playback = None
    return
  if action == 'pause':
    playback['paused'] = not playback['paused']
  elif action in ('left', 'right', 'back10', 'forward10', 'step', 'backstep', 'first'):
    offset = {'left': -300, 'right': 300, 'back10': -600, 'forward10': 600,
              'step': 1, 'backstep': -1, 'first': playback['start'] - playback['index']}[action]
    playback['position'] = max(playback['start'], min(playback['end'], playback['index'] + offset))
    playback['index'] = int(playback['position'])
    if action in ('step', 'backstep'):
      playback['paused'] = True
    apply_frame(app)
  elif action == 'speed':
    options = (.25, .5, 1., 2., 4.)
    playback['speed'] = options[(options.index(playback['speed']) + 1) % len(options)]
  elif action in ('hud', 'inputs', 'trajectory', 'details'):
    key = 'show_' + action
    playback[key] = not playback[key]
  elif action == 'filter':
    options = ('all', 'damage', 'heal', 'break', 'skill', 'smash', 'haste', 'hit', 'glv', 'finish', 'highlight', 'clip', 'none')
    playback['event_filter'] = options[(options.index(playback['event_filter']) + 1) % len(options)]
  elif action == 'clip':
    if playback['clip_mark'] is None:
      playback['clip_mark'] = playback['index']
      app.rating_error = 'クリップ開始位置を設定しました。終了位置で C を押してください'
    elif playback['clip_end'] is None:
      start = playback['clip_mark']
      end = playback['index']
      if end <= start:
        app.rating_error = '終了位置は開始位置より後にしてください'
      else:
        playback['clip_end'] = end
        app.rating_error = '範囲をドラッグ調整 / P: プレビュー / C: 保存 / Esc: キャンセル'
    else:
      start, end = playback['clip_mark'], playback['clip_end']
      if end > start:
        try:
          if playback.get('editing_clip'):
            app.mastery_store.update_clip(playback['editing_clip'], start_tick=start, end_tick=end)
          else:
            app.mastery_store.create_clip(playback['match_id'], start, end, f"Clip {start / 60:.1f}-{end / 60:.1f}s")
          playback['clip_mark'] = playback['clip_end'] = playback['preview_end'] = None
          app.rating_error = 'クリップを保存しました'
        except (ValueError, OSError, sqlite3.Error) as exc:
          app.rating_error = f'クリップを保存できません: {exc}'
  elif action == 'preview' and playback['clip_mark'] is not None and playback['clip_end'] is not None:
    playback['position'] = playback['index'] = playback['clip_mark']
    playback['preview_end'] = playback['clip_end']
    playback['paused'] = False
    apply_frame(app)


def start_clip(app, clip, pg, assets):
  start_playback(app, clip['match_id'], pg, assets)
  playback = app.replay_playback
  if not 0 <= clip['start_tick'] < clip['end_tick'] < len(playback['frames']):
    app.state = 'mypage'
    raise ValueError('clip range is outside replay')
  playback['start'] = clip['start_tick']
  playback['end'] = clip['end_tick']
  playback['index'] = clip['start_tick']
  playback['position'] = float(clip['start_tick'])
  apply_frame(app)


def seek(app, fraction):
  playback = app.replay_playback
  fraction = max(0.0, min(1.0, fraction))
  playback['position'] = playback['start'] + round(fraction * (playback['end'] - playback['start']))
  playback['index'] = int(playback['position'])
  apply_frame(app)


def seek_timeline(app, fraction, width):
  playback = app.replay_playback
  fraction = max(0.0, min(1.0, fraction))
  span = max(1, playback['end'] - playback['start'])
  target = playback['start'] + fraction * span
  visible = [(tick, kind) for tick, kind in playback['markers']
             if playback['start'] <= tick <= playback['end']
             and playback['event_filter'] in ('all', kind)]
  if visible:
    nearest = min(visible, key=lambda marker: abs(marker[0] - target))
    if abs(nearest[0] - target) <= span * 7 / max(1, width):
      fraction = (nearest[0] - playback['start']) / span
  seek(app, fraction)


def adjust_clip_marker(app, marker, fraction):
  playback = app.replay_playback
  if playback['clip_mark'] is None or playback['clip_end'] is None:
    return
  fraction = max(0.0, min(1.0, fraction))
  tick = playback['start'] + round(fraction * (playback['end'] - playback['start']))
  if marker == 'start':
    playback['clip_mark'] = min(tick, playback['clip_end'] - 1)
  elif marker == 'end':
    playback['clip_end'] = max(tick, playback['clip_mark'] + 1)
