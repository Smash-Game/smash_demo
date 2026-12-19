"""60Hz 固定tick UDP サーバー本体（GameServer）と MessagePack メッセージディスパッチ。"""
import time

from smash_demo.server.app.cli import WindowsTimerResolution, parse_args
from smash_demo.server.app.stats import ServerStats
from smash_demo.server.match import InputValidator, MatchManager, make_match
from smash_demo.server.net import ConnectionManager, UdpTransport
from smash_demo.server.room import RoomError, RoomManager
from smash_demo.server.snapshot import SnapshotManager, ball_state
from smash_demo.shared.protocol import (
    Message,
    MessageType,
    ProtocolError,
    decode_message,
    encode_message,
)

TICK_RATE = 60
MATCH_END_DELAY = 3.0


class GameServer:
  def __init__(self, args):
    self.args = args
    self.transport = UdpTransport(args.host, args.port)
    self.connection_manager = ConnectionManager()
    self.room_manager = RoomManager()
    self.stats = ServerStats(args.stats, args.stats_interval, TICK_RATE)
    self.next_tick = time.monotonic()

  def _send_bytes(self, endpoint, data: bytes) -> bool:
    if self.transport.send_bytes(data, endpoint):
      self.stats.record_send(len(data))
      return True
    self.stats.record_send_error()
    return False

  def send_protocol(
      self,
      session,
      message_type: MessageType,
      payload: dict,
      request_id: bytes | None = None,
      server_tick: int | None = None,
      cache_request: bool = False,
  ) -> bytes | None:
    message = Message(
        type=message_type,
        seq=self.connection_manager.next_seq(session),
        payload=payload,
        session_id=session.session_id,
        ack=session.last_received_seq,
        server_tick=server_tick,
        request_id=request_id,
    )
    try:
      data = encode_message(message)
    except ProtocolError as exc:
      self.stats.record_send_error()
      now = time.monotonic()
      if now - session.last_encoding_error >= 5.0:
        print(
            f"Protocol {message_type.name} to {session.endpoint} "
            f"could not be encoded: {exc}",
            flush=True,
        )
        session.last_encoding_error = now
      return None
    if not self._send_bytes(session.endpoint, data):
      return None
    if cache_request and request_id is not None:
      self.connection_manager.cache_response(session, request_id, data)
    return data

  def send_error(
      self,
      endpoint,
      session,
      code: str,
      message: str,
      request_id: bytes | None = None,
  ) -> None:
    response = Message(
        type=MessageType.ERROR,
        seq=self.connection_manager.next_seq(session) if session else 0,
        payload={
            "code": code,
            "message": message[:256],
            "retryable": False,
        },
        session_id=session.session_id if session else None,
        ack=session.last_received_seq if session else None,
        request_id=request_id,
    )
    try:
      data = encode_message(response)
    except ProtocolError:
      self.stats.record_send_error()
      return
    if self._send_bytes(endpoint, data) and session and request_id is not None:
      self.connection_manager.cache_response(session, request_id, data)

  def send_room_status(
      self,
      endpoint,
      room,
      client,
      *,
      request_id: bytes | None = None,
      cache_request: bool = False,
  ) -> None:
    session = self.connection_manager.for_endpoint(endpoint)
    if session is None:
      return
    roster = self.room_manager.roster(room)
    owner = next((member for member in roster if member["owner"]), None)
    if owner is None:
      return
    if (
        room["phase"] == "playing"
        and session.match_started_id != room["match_id"]
    ):
      start_tick = room["tick"]
      start_payload = {
          "match_id": room["match_id"],
          "rule_set_id": "fixed-skills-v1",
          "server_tick": start_tick,
          "players": [
              {
                  "player_id": player_id,
                  "character_ids": list(player.fixed_team),
              }
              for player_id, player in enumerate(room["players"], start=1)
          ],
      }
      self.send_protocol(
          session, MessageType.MATCH_START, start_payload, server_tick=start_tick
      )
      session.match_started_id = room["match_id"]

    members = [
        {
            "member_id": member["member_id"],
            "display_name": member["display_name"],
            "role": member["role"],
            "ready": member["ready"],
            "in_match": member["in_match"],
        }
        for member in roster
    ]
    self.send_protocol(
        session,
        MessageType.ROOM_STATUS,
        {
            "room_id": room["code"],
            "phase": room["phase"],
            "owner_member_id": owner["member_id"],
            "pause_owner_member_id": room.get("pause_owner_member_id"),
            "pause_key_config_active": room.get("pause_key_config_active", False),
            "pause_key_config_ready_member_ids": room.get("pause_key_config_ready_member_ids", []),
            "pause_key_config_bindings": room.get("pause_key_config_bindings", {}),
            "self_member_id": client["member_id"],
            "members": members,
            "last_result": room["last_result"],
        },
        request_id=request_id,
        cache_request=cache_request,
    )

  def broadcast_status(
      self,
      room,
      *,
      requester_endpoint=None,
      request_id: bytes | None = None,
      cache_requester: bool = False,
  ) -> None:
    self.room_manager.sync_client_roles(room)
    for endpoint, client in list(room["clients"].items()):
      is_requester = endpoint == requester_endpoint and request_id is not None
      self.send_room_status(
          endpoint,
          room,
          client,
          request_id=request_id if is_requester else None,
          cache_request=cache_requester if is_requester else False,
      )

  def remove_member_and_notify(self, room_code: str, endpoint, now: float) -> None:
    room = self.room_manager.leave_room(room_code, endpoint, now)
    self.connection_manager.remove(endpoint)
    if room is not None and room["clients"]:
      self.broadcast_status(room)

  def _handle_message(self, message: Message, endpoint, now: float) -> None:
    if message.type == MessageType.HELLO:
      session = self.connection_manager.establish(
          endpoint, message.payload["client_nonce"], now
      )
      if session is None:
        self.send_error(
            endpoint,
            None,
            "SESSION_EXISTS",
            "This endpoint already has an active session.",
        )
        return
      self.connection_manager.accept_sequence(session, message.seq)
      self.send_protocol(
          session,
          MessageType.WELCOME,
          {
              "session_id": session.session_id,
              "heartbeat_interval_ms": 500,
              "timeout_ms": 5000,
          },
      )
      return

    session = self.connection_manager.get(endpoint, message.session_id)
    if session is None:
      return
    self.connection_manager.touch(session, now)
    request_id = message.request_id
    if request_id is not None:
      cached = self.connection_manager.cached_response(session, request_id)
      if cached is not None:
        self._send_bytes(endpoint, cached)
        return
    if not self.connection_manager.accept_sequence(session, message.seq):
      return

    payload = message.payload
    room_code, room = self.room_manager.get_for_endpoint(endpoint)
    client = room["clients"].get(endpoint) if room else None

    if message.type in (MessageType.ROOM_CREATE, MessageType.ROOM_JOIN):
      try:
        room_code, room, client, joined = self.room_manager.create_or_join(
            create=message.type == MessageType.ROOM_CREATE,
            endpoint=endpoint,
            client_id=session.client_id,
            team=payload["team"],
            name=payload.get("name", ""),
            room_code=payload.get("room_code"),
            now=now,
        )
      except RoomError as exc:
        self.send_error(endpoint, session, exc.code, exc.message, request_id)
        return
      if joined:
        print(
            f"Player {client['member_id']} joined room {room_code} "
            f"from {endpoint[0]}:{endpoint[1]}"
        )
        self.broadcast_status(
            room,
            requester_endpoint=endpoint,
            request_id=request_id,
            cache_requester=True,
        )
      else:
        self.send_room_status(
            endpoint, room, client, request_id=request_id, cache_request=True
        )
      return

    if message.type == MessageType.LEAVE:
      if room is None:
        self.connection_manager.remove(endpoint)
      else:
        self.remove_member_and_notify(room_code, endpoint, now)
      return

    if message.type == MessageType.PING:
      if client is not None:
        client["last_seen"] = now
      self.send_protocol(
          session, MessageType.PONG, {"ping_seq": payload["ping_seq"]}
      )
      return

    if message.type == MessageType.HEARTBEAT:
      if client is not None:
        client["last_seen"] = now
      return

    if room is None or client is None:
      self.send_error(
          endpoint,
          session,
          "INVALID_PHASE",
          "Join a room before sending room control messages."
          if message.type != MessageType.INPUT
          else "Join a room before sending match input.",
          request_id,
      )
      return

    if message.type == MessageType.ROLE_ASSIGN:
      try:
        self.room_manager.assign_role(
            room, endpoint, payload["member_id"], payload["role"], now
        )
      except RoomError as exc:
        self.send_error(endpoint, session, exc.code, exc.message, request_id)
        return
      self.broadcast_status(
          room,
          requester_endpoint=endpoint,
          request_id=request_id,
          cache_requester=True,
      )
      return

    if message.type == MessageType.SELECT_PLAYERS:
      try:
        self.room_manager.select_players(
            room, endpoint, payload["member_ids"], now
        )
      except RoomError as exc:
        self.send_error(endpoint, session, exc.code, exc.message, request_id)
        return
      self.broadcast_status(
          room,
          requester_endpoint=endpoint,
          request_id=request_id,
          cache_requester=True,
      )
      return

    if message.type in (MessageType.PAUSE, MessageType.RESUME):
      try:
        if message.type == MessageType.PAUSE:
          self.room_manager.pause_match(room, endpoint, now)
        else:
          self.room_manager.resume_match(room, endpoint, now)
      except RoomError as exc:
        self.send_error(endpoint, session, exc.code, exc.message, request_id)
        return
      self.broadcast_status(
          room, requester_endpoint=endpoint, request_id=request_id,
          cache_requester=True,
      )
      if message.type == MessageType.PAUSE:
        self._send_room_snapshots(room)
      return

    if message.type == MessageType.PAUSE_KEY_CONFIG:
      try:
        self.room_manager.pause_key_config(
            room, endpoint, payload["action"], now,
            payload.get("keyboard_keys"), payload.get("controller_buttons"),
        )
      except RoomError as exc:
        self.send_error(endpoint, session, exc.code, exc.message, request_id)
        return
      self.broadcast_status(
          room, requester_endpoint=endpoint, request_id=request_id,
          cache_requester=True,
      )
      return

    if message.type == MessageType.REMATCH:
      try:
        self.room_manager.begin_rematch(room, endpoint, now)
      except RoomError as exc:
        self.send_error(endpoint, session, exc.code, exc.message, request_id)
        return
      self.broadcast_status(
          room, requester_endpoint=endpoint, request_id=request_id,
          cache_requester=True,
      )
      return

    if message.type == MessageType.TEAM_SUBMIT:
      try:
        client, selected_members, all_ready = self.room_manager.submit_team(
            room, endpoint, payload["character_ids"], now
        )
      except RoomError as exc:
        self.send_protocol(
            session,
            MessageType.TEAM_ACK,
            {"accepted": False, "reason": exc.message[:256]},
            request_id=request_id,
            cache_request=True,
        )
        return
      if all_ready:
        MatchManager.start(
            room, [member["team"] for member in selected_members], make_match
        )
        for member in room["clients"].values():
          member["last_seq"] = -1
          member["ack"] = 0
          member["events"].clear()
        room["countdown_ticks"] = 180
        for member in room["clients"].values():
          member["move"] = [0.0, 0.0]
        room["phase"] = "playing"
        self.broadcast_status(room)
        print(
            f"Match started in room {room_code}: Player "
            f"{selected_members[0]['member_id']} vs "
            f"Player {selected_members[1]['member_id']}"
        )
      else:
        self.broadcast_status(room)
      self.send_protocol(
          session,
          MessageType.TEAM_ACK,
          {"accepted": True},
          request_id=request_id,
          cache_request=True,
      )
      return

    if message.type == MessageType.INPUT:
      if room.get("phase") in ("finished", "lobby", "paused"):
        client["last_seen"] = now
        return
      client["last_seen"] = now
      try:
        converted = InputValidator.validate(message, session, client, room)
      except ProtocolError as exc:
        self.send_error(endpoint, session, "INVALID_PHASE", str(exc))
        return
      if converted is not None:
        MatchManager.apply_input(room, client, converted)
      return

    self.send_error(
        endpoint,
        session,
        "INVALID_MESSAGE",
        "Message type is not valid from a client.",
    )

  def _send_room_snapshots(self, room) -> None:
    for endpoint, client in room["clients"].items():
      session = self.connection_manager.for_endpoint(endpoint)
      if session is None:
        continue
      snapshot = SnapshotManager.payload(room, client, room["tick"], ball_state)
      if room.get("countdown_ticks", 0):
        snapshot["countdown_ticks"] = room["countdown_ticks"]
      self.send_protocol(
          session,
          MessageType.SNAPSHOT,
          snapshot,
          server_tick=room["tick"],
      )
      if room["phase"] == "finished":
        self.send_protocol(
            session,
            MessageType.MATCH_END,
            {
                "match_id": room["match_id"],
                "winner": room.get("winner_pid") or "draw",
                "reason": room.get("end_reason", "hp_zero"),
                "server_tick": room["tick"],
            },
            server_tick=room["tick"],
        )

  def step_tick(self, now: float) -> None:
    scheduled_tick = self.next_tick
    tick_started = time.perf_counter()
    dt = 1.0 / TICK_RATE
    self.next_tick += dt
    if now - self.next_tick > 0.25:
      self.next_tick = now

    rooms = self.room_manager.rooms
    for room_code, room in list(rooms.items()):
      room["tick"] += 1
      stale_members = [
          endpoint
          for endpoint, client in room["clients"].items()
          if now - client["last_seen"] > 5.0
      ]
      for endpoint in stale_members:
        self.remove_member_and_notify(room_code, endpoint, now)
        if room_code not in rooms:
          break
      if room_code not in rooms:
        continue
      if room["phase"] in ("lobby", "team_select"):
        if now - room["last_waiting_status"] >= 0.5:
          self.broadcast_status(room)
          room["last_waiting_status"] = now
        continue
      if room["phase"] == "paused":
        if now - room["last_waiting_status"] >= 0.5:
          self.broadcast_status(room)
          self._send_room_snapshots(room)
          room["last_waiting_status"] = now
        continue
      if room["phase"] == "finished" and now - room["finished_at"] >= MATCH_END_DELAY:
        self.room_manager.reset_to_lobby(room)
        self.broadcast_status(room)
        continue
      if room["phase"] == "finished":
        if (
            room["last_finished_status"] is None
            or now - room["last_finished_status"] >= 0.5
        ):
          self.broadcast_status(room)
          room["last_finished_status"] = now
        if room["finished_snapshot_sent"]:
          continue
      if room["phase"] == "playing":
        if room.get("countdown_ticks", 0):
          self._send_room_snapshots(room)
          room["countdown_ticks"] -= 1
          continue
        winner_pid = MatchManager.update(room, dt)
        if winner_pid is not None:
          room["winner"] = f"{winner_pid}P WIN!"
          room["winner_pid"] = winner_pid
          room["end_reason"] = "hp_zero"
          room["last_result"] = room["winner"]
          room["phase"] = "finished"
          room["finished_at"] = now
          room["finished_snapshot_sent"] = False
          room["last_finished_status"] = now

      self._send_room_snapshots(room)
      if room["phase"] == "finished":
        room["finished_snapshot_sent"] = True

    self.stats.record_tick(now, scheduled_tick, tick_started, rooms)

  def run(self) -> None:
    print(f"Listening on UDP {self.args.host}:{self.args.port} ({TICK_RATE} Hz)")
    try:
      with WindowsTimerResolution(self.args.high_resolution_timer):
        while True:
          now = time.monotonic()
          timeout = max(0.0, min(0.01, self.next_tick - now))
          for raw, endpoint in self.transport.poll_packets(timeout):
            self.stats.record_recv(len(raw))
            try:
              message = decode_message(raw)
            except ProtocolError:
              continue
            self._handle_message(message, endpoint, time.monotonic())

          now = time.monotonic()
          stale_sessions = [
              session.endpoint
              for session in self.connection_manager.sessions()
              if session.endpoint not in self.room_manager.endpoint_rooms
              and now - session.last_seen > 5.0
          ]
          for endpoint in stale_sessions:
            self.connection_manager.remove(endpoint)
          if now >= self.next_tick:
            self.step_tick(now)
    except KeyboardInterrupt:
      print("Server stopped")
    finally:
      self.transport.close()


def main(argv=None) -> None:
  args = parse_args(argv)
  GameServer(args).run()
