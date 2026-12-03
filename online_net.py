"""Small UDP client for low-latency online matches."""
import socket
import time
import uuid
from collections import deque

from protocol import Message, MessageType, ProtocolError, decode_message, encode_message

SNAPSHOT_TICK_RATE = 60.0
CONTROL_RETRY_INTERVAL = 0.5


class OnlineClient:
    def __init__(self, address, team=None, room_code=None, create_room=False, name=""):
        host, sep, port = address.rpartition(":")
        if not sep or not host:
            raise ValueError("Server address must be host:port")
        port = int(port)
        if not 1 <= port <= 65535:
            raise ValueError("Server port must be between 1 and 65535")
        self.server = (socket.gethostbyname(host), port)
        self.team = list(team) if team is not None else ["Power", "Rainbless", "Speed"]
        self.room_code = room_code
        self.create_room = create_room
        self.name = str(name).strip()[:24] if name else ""
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setblocking(False)
        self.client_nonce = uuid.uuid4().bytes
        self.session_id = None
        self.message_seq = 0
        self.handshake_packet = None
        self.pending_controls = {}
        self.initial_request_sent = False
        self.match_id = None
        self.pid = None
        self.started = False
        self.phase = "lobby"
        self.phase_changed_from = None
        self.role = "lobby"
        self.member_id = None
        self.is_owner = False
        self.roster = []
        self.last_result = ""
        self.last_join = 0.0
        self.last_heartbeat = 0.0
        self.seq = 0
        self.event_seq = 0
        self.pending_events = []
        self.pending_inputs = []
        self.last_ping = 0.0
        self.ping_seq = 0
        self.pending_pings = {}
        self.rtt_ms = None
        self.jitter_ms = None
        self.last_rtt_sample_ms = None
        self.snapshot_jitter_ms = 0.0
        self.interpolation_delay_ticks = 1.0
        self.input_ack = 0
        self.last_tick = -1
        self.held_skills = set()
        self.latest = None
        self.snapshot_history = deque(maxlen=4)
        self.skill_ack = 0
        self.team_submitted = False
        self.team_acknowledged = False
        self.last_team_submit = 0.0
        self.last_received = time.monotonic()

    def _next_message(self, message_type, payload, request_id=None):
        message = Message(
            type=message_type,
            seq=self.message_seq,
            payload=payload,
            session_id=self.session_id,
            request_id=request_id,
        )
        self.message_seq = (self.message_seq + 1) & 0xFFFFFFFF
        return message

    def _send_message(self, message):
        self.sock.sendto(encode_message(message), self.server)

    def _send_control(self, message_type, payload):
        if self.session_id is None:
            return
        request_id = uuid.uuid4().bytes
        message = self._next_message(message_type, payload, request_id)
        packet = encode_message(message)
        self.pending_controls[request_id] = {
            "packet": packet,
            "last_sent": time.monotonic(),
        }
        self.sock.sendto(packet, self.server)

    def _send_initial_room_request(self):
        if self.initial_request_sent:
            return
        if self.create_room:
            self._send_control(
                MessageType.ROOM_CREATE, {"team": self.team, "name": self.name})
        else:
            self._send_control(
                MessageType.ROOM_JOIN,
                {"room_code": self.room_code, "team": self.team, "name": self.name})
        self.initial_request_sent = True
        self.last_join = time.monotonic()

    def _retry_pending(self, now):
        if self.session_id is None:
            if (self.handshake_packet is not None
                    and now - self.last_join >= CONTROL_RETRY_INTERVAL):
                self.sock.sendto(self.handshake_packet, self.server)
                self.last_join = now
            return
        for request in self.pending_controls.values():
            if now - request["last_sent"] >= CONTROL_RETRY_INTERVAL:
                self.sock.sendto(request["packet"], self.server)
                request["last_sent"] = now

    def start(self):
        hello = Message(
            type=MessageType.HELLO,
            seq=self.message_seq,
            payload={"client_nonce": self.client_nonce},
        )
        self.message_seq = (self.message_seq + 1) & 0xFFFFFFFF
        self.handshake_packet = encode_message(hello)
        self.sock.sendto(self.handshake_packet, self.server)
        self.last_join = time.monotonic()

    def select_players(self, member_ids):
        self._send_control(
            MessageType.SELECT_PLAYERS, {"member_ids": list(member_ids)})

    def set_member_role(self, member_id, role):
        self._send_control(
            MessageType.ROLE_ASSIGN,
            {"member_id": member_id, "role": role.lower()})
        for member in self.roster:
            if member.get("id") == member_id or (
                    role in ("1P", "2P") and member.get("room_role") == role):
                member["room_role"] = "spectator"
        for member in self.roster:
            if member.get("id") == member_id:
                member["room_role"] = role

    def submit_team(self, team):
        self.team = list(team)
        self.team_submitted = True
        self.team_acknowledged = False
        self.last_team_submit = time.monotonic()
        self._send_control(
            MessageType.TEAM_SUBMIT, {"character_ids": self.team})

    def _reset_match_inputs(self):
        self.seq = 0
        self.event_seq = 0
        self.pending_events.clear()
        self.pending_inputs.clear()
        self.input_ack = -1
        self.skill_ack = 0
        self.held_skills.clear()

    def _reset_snapshot_history(self):
        self.snapshot_history.clear()
        self.snapshot_jitter_ms = 0.0
        self.interpolation_delay_ticks = 1.0

    def _record_snapshot(self, packet, received_at):
        tick = packet.get("tick")
        if self.snapshot_history and type(tick) is int:
            previous_received, previous_packet = self.snapshot_history[-1]
            previous_tick = previous_packet.get("tick")
            if type(previous_tick) is int and tick > previous_tick:
                expected_interval = (tick - previous_tick) / SNAPSHOT_TICK_RATE
                actual_interval = received_at - previous_received
                sample_jitter = abs(actual_interval - expected_interval) * 1000.0
                self.snapshot_jitter_ms += (
                    sample_jitter - self.snapshot_jitter_ms) / 16.0
        self.snapshot_history.append((received_at, packet))

    def update_interpolation_delay(self, dt):
        jitter_ms = max(self.jitter_ms or 0.0, self.snapshot_jitter_ms)
        tick_ms = 1000.0 / SNAPSHOT_TICK_RATE
        target_ticks = min(4.0, max(1.0, 1.0 + 2.0 * jitter_ms / tick_ms))
        adjustment = min(1.0, max(0.0, dt) * 3.0)
        self.interpolation_delay_ticks += (
            target_ticks - self.interpolation_delay_ticks) * adjustment

    def _send_ping(self, now):
        if self.session_id is None or now - self.last_ping < 1.0:
            return
        for seq, sent_at in list(self.pending_pings.items()):
            if now - sent_at > 5.0:
                self.pending_pings.pop(seq, None)
        self.ping_seq = (self.ping_seq + 1) & 0xFFFFFFFF
        self.pending_pings[self.ping_seq] = now
        self.last_ping = now
        self._send_message(self._next_message(
            MessageType.PING, {"ping_seq": self.ping_seq}))

    def send_input(self, move, skill_indices, dt=0.0):
        now = time.monotonic()
        self._send_ping(now)
        if self.session_id is None:
            return
        if self.phase != "playing" or self.role != "player":
            if now - self.last_heartbeat > 0.5:
                self._send_message(self._next_message(
                    MessageType.HEARTBEAT, {}))
                self.last_heartbeat = now
            return
        down = set(skill_indices)
        for idx in down - self.held_skills:
            self.event_seq = (self.event_seq + 1) & 0xFFFFFFFF
            self.pending_events.append({"n": self.event_seq, "slot": idx})
        self.held_skills = down
        self.seq = (self.seq + 1) & 0xFFFFFFFF
        self.pending_inputs.append((self.seq, float(move[0]), float(move[1]), float(dt)))
        if len(self.pending_inputs) > 120:
            self.pending_inputs = self.pending_inputs[-120:]
        self._send_message(self._next_message(
            MessageType.INPUT,
            {
                "input_seq": self.seq,
                "move_x": float(move[0]),
                "move_y": float(move[1]),
                "skill_events": [
                    {"event_seq": event["n"], "slot": event["slot"]}
                    for event in self.pending_events[:8]
                ],
            },
        ))

    @staticmethod
    def _sequence_is_acked(sequence, acknowledgement):
        if acknowledgement < 0:
            return False
        difference = (acknowledgement - sequence) & 0xFFFFFFFF
        return difference < 0x80000000

    def _room_status_packet(self, message):
        payload = message.payload
        if "self_member_id" not in payload:
            raise ProtocolError(
                "server ROOM_STATUS is missing the session member identifier")
        phase = payload["phase"]
        if phase != self.phase:
            self.phase_changed_from = self.phase
        if phase == "playing" and self.phase != "playing":
            self._reset_match_inputs()
            self._reset_snapshot_history()

        members = payload["members"]
        roster = []
        self_member = None
        for member in members:
            member_id = member["member_id"]
            room_role = member["role"]
            match_pid = (
                1 if room_role == "1p" else
                2 if room_role == "2p" else None
            )
            roster.append({
                "id": member_id,
                "name": member["display_name"],
                "owner": member_id == payload["owner_member_id"],
                "in_match": member["in_match"],
                "match_pid": match_pid if member["in_match"] else None,
                "room_role": room_role.upper() if match_pid else "spectator",
                "ready": member["ready"],
            })
            if member_id == payload["self_member_id"]:
                self_member = member

        if self_member is None:
            raise ProtocolError("room_status does not contain this session's member")
        role_name = self_member["role"]
        self.pid = (
            1 if role_name == "1p" else
            2 if role_name == "2p" else None
        ) if self_member["in_match"] else None
        if phase == "team_select":
            self.role = "team_select" if self.pid is not None else "spectator"
        elif phase in ("playing", "finished"):
            self.role = "player" if self.pid is not None else "spectator"
        else:
            self.role = "lobby"
        self.member_id = payload["self_member_id"]
        self.is_owner = self.member_id == payload["owner_member_id"]
        self.roster = roster
        self.team_acknowledged = bool(self_member["ready"])
        self.phase = phase
        self.started = phase in ("playing", "finished")
        self.last_result = payload.get("last_result", self.last_result)
        self.room_code = payload["room_id"]
        if phase == "lobby":
            self.team_submitted = False
            self.team_acknowledged = False
        return {
            "type": "status",
            "mode": "fixed",
            "phase": phase,
            "started": self.started,
            "pid": self.pid,
            "role": self.role,
            "member_id": self.member_id,
            "owner": self.is_owner,
            "roster": roster,
            "last_result": self.last_result,
            "room": self.room_code,
            "message": "",
        }

    def _snapshot_packet(self, message):
        payload = message.payload
        tick = payload["server_tick"]
        if tick <= self.last_tick:
            return None
        self.last_tick = tick
        phase = payload["phase"]
        if phase != self.phase:
            self.phase_changed_from = self.phase
        if phase == "playing" and self.phase != "playing":
            self._reset_match_inputs()
            self._reset_snapshot_history()
        self.phase = phase
        self.started = True
        self.input_ack = payload["input_ack"]
        self.pending_inputs = [
            item for item in self.pending_inputs
            if not self._sequence_is_acked(item[0], self.input_ack)
        ]
        skill_ack = payload["skill_ack"]
        if self._sequence_is_acked(self.skill_ack, skill_ack):
            self.skill_ack = skill_ack
        self.pending_events = [
            event for event in self.pending_events
            if not self._sequence_is_acked(event["n"], self.skill_ack)
        ]
        winner = payload.get("winner")
        state = {
            "mode": "fixed",
            "players": payload["players"],
            "ball": payload["ball"],
            "winner": (
                "1P WIN!" if winner == 1 else
                "2P WIN!" if winner == 2 else
                "Draw" if winner == "draw" else None
            ),
        }
        packet = {
            "type": "snapshot",
            "tick": tick,
            "state": state,
            "input_ack": self.input_ack,
            "skill_ack": self.skill_ack,
        }
        self._record_snapshot(packet, time.monotonic())
        return packet

    def poll(self):
        received = None
        self._retry_pending(time.monotonic())
        while True:
            try:
                raw, addr = self.sock.recvfrom(65535)
            except BlockingIOError:
                break
            except ConnectionResetError:
                # Windows can report an ICMP error when a UDP server has not started yet.
                continue
            if addr != self.server:
                continue
            try:
                message = decode_message(raw)
            except ProtocolError:
                continue
            now = time.monotonic()
            if message.type == MessageType.WELCOME:
                session_id = message.payload["session_id"]
                if self.session_id is not None and self.session_id != session_id:
                    continue
                self.session_id = session_id
                self.last_received = now
                self._send_initial_room_request()
                continue
            if message.session_id != self.session_id or self.session_id is None:
                continue

            self.last_received = now
            if message.request_id is not None:
                self.pending_controls.pop(message.request_id, None)

            if message.type == MessageType.ROOM_STATUS:
                received = self._room_status_packet(message)
            elif message.type == MessageType.TEAM_ACK:
                self.team_acknowledged = message.payload["accepted"]
                if not self.team_acknowledged:
                    self.last_result = message.payload.get("reason", "")
            elif message.type == MessageType.MATCH_START:
                self.match_id = message.payload["match_id"]
                if self.phase != "playing":
                    self.phase_changed_from = self.phase
                    self._reset_match_inputs()
                    self._reset_snapshot_history()
                self.phase = "playing"
                self.started = True
            elif message.type == MessageType.SNAPSHOT:
                snapshot = self._snapshot_packet(message)
                if snapshot is not None:
                    received = snapshot
            elif message.type == MessageType.MATCH_END:
                if self.phase == "finished":
                    continue
                winner = message.payload["winner"]
                self.phase = "finished"
                self.started = True
                self.last_result = (
                    "1P WIN!" if winner == 1 else
                    "2P WIN!" if winner == 2 else "Draw"
                )
                received = {
                    "type": "status",
                    "mode": "fixed",
                    "phase": "finished",
                    "started": True,
                    "last_result": self.last_result,
                }
            elif message.type == MessageType.ERROR:
                received = {
                    "type": "error",
                    "code": message.payload["code"],
                    "message": message.payload.get("message", ""),
                    "retryable": message.payload["retryable"],
                }
            elif message.type == MessageType.PONG:
                seq = message.payload["ping_seq"]
                sent_at = self.pending_pings.pop(seq, None)
                if sent_at is None:
                    continue
                sample_ms = max(0.0, now - sent_at) * 1000.0
                if self.rtt_ms is None:
                    self.rtt_ms = sample_ms
                    self.jitter_ms = 0.0
                else:
                    variation = abs(sample_ms - self.last_rtt_sample_ms)
                    self.jitter_ms += (variation - self.jitter_ms) / 16.0
                    self.rtt_ms += (sample_ms - self.rtt_ms) / 8.0
                self.last_rtt_sample_ms = sample_ms
        return received

    def close(self):
        try:
            if self.session_id is not None:
                message = self._next_message(
                    MessageType.LEAVE, {"reason": "intentional"},
                    uuid.uuid4().bytes)
                self._send_message(message)
        except OSError:
            pass
        finally:
            self.sock.close()
