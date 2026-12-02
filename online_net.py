"""Small UDP client for low-latency online matches."""
import json
import socket
import time
import uuid
from collections import deque

SNAPSHOT_TICK_RATE = 60.0


class OnlineClient:
    def __init__(self, address, team=None, room_code=None, create_room=False):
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
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setblocking(False)
        self.client_id = uuid.uuid4().hex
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

    def start(self):
        self._send(self._room_request())
        self.last_join = time.monotonic()

    def _room_request(self):
        request = {"type": "create_room" if self.create_room else "join",
                   "id": self.client_id, "team": self.team}
        if self.room_code is not None:
            request["room"] = self.room_code
        return request

    def _send(self, payload):
        self.sock.sendto(json.dumps(payload, separators=(",", ":")).encode("utf-8"), self.server)

    def select_players(self, member_ids):
        self._send({"type": "select_players", "id": self.client_id, "members": member_ids})

    def set_member_role(self, member_id, role):
        self._send({"type": "set_role", "id": self.client_id,
                    "member": member_id, "role": role})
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
        self._send({"type": "team_ready", "id": self.client_id, "team": self.team})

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
        if now - self.last_ping < 1.0:
            return
        for seq, sent_at in list(self.pending_pings.items()):
            if now - sent_at > 5.0:
                self.pending_pings.pop(seq, None)
        self.ping_seq += 1
        self.pending_pings[self.ping_seq] = now
        self.last_ping = now
        self._send({"type": "ping", "id": self.client_id, "seq": self.ping_seq})

    def send_input(self, move, skill_indices, dt=0.0):
        now = time.monotonic()
        self._send_ping(now)
        if self.phase == "lobby":
            if now - self.last_join > 0.5:
                self._send(self._room_request())
                self.last_join = now
            return
        if (self.phase == "team_select" and self.role == "team_select"
                and self.team_submitted and not self.team_acknowledged
                and now - self.last_team_submit > 0.5):
            self.last_team_submit = now
            self._send({"type": "team_ready", "id": self.client_id, "team": self.team})
            return
        if self.phase != "playing" or self.role != "player":
            if now - self.last_heartbeat > 0.5:
                self._send({"type": "heartbeat", "id": self.client_id})
                self.last_heartbeat = now
            return
        down = set(skill_indices)
        for idx in down - self.held_skills:
            self.event_seq += 1
            self.pending_events.append({"n": self.event_seq, "slot": idx})
        self.held_skills = down
        self.seq += 1
        self.pending_inputs.append((self.seq, float(move[0]), float(move[1]), float(dt)))
        if len(self.pending_inputs) > 120:
            self.pending_inputs = self.pending_inputs[-120:]
        self._send({"type": "input", "id": self.client_id, "seq": self.seq,
                    "move": [float(move[0]), float(move[1])],
                    "events": self.pending_events[:8]})

    def poll(self):
        received = None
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
                packet = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if not isinstance(packet, dict):
                continue
            self.last_received = time.monotonic()
            if packet.get("type") == "status":
                phase = packet.get("phase", "playing" if packet.get("started") else "lobby")
                if phase != self.phase:
                    self.phase_changed_from = self.phase
                if phase == "playing" and self.phase != "playing":
                    self._reset_match_inputs()
                    self._reset_snapshot_history()
                self.pid = packet.get("pid", self.pid)
                self.started = bool(packet.get("started"))
                self.phase = phase
                self.role = packet.get("role", "player" if self.started else "lobby")
                self.member_id = packet.get("member_id", self.member_id)
                self.is_owner = bool(packet.get("owner", self.is_owner))
                roster = packet.get("roster")
                if isinstance(roster, list):
                    self.roster = roster
                    self_member = next(
                        (member for member in roster
                         if member.get("id") == self.member_id), None)
                    if self_member is not None:
                        self.team_acknowledged = bool(self_member.get("ready"))
                self.last_result = packet.get("last_result", self.last_result)
                self.room_code = packet.get("room", self.room_code)
                if self.phase == "lobby":
                    self.team_submitted = False
                    self.team_acknowledged = False
            elif packet.get("type") == "snapshot":
                tick_no = packet.get("tick", -1)
                if tick_no <= self.last_tick:
                    continue
                self.last_tick = tick_no
                phase = packet.get("phase", "playing")
                if phase != self.phase:
                    self.phase_changed_from = self.phase
                if phase == "playing" and self.phase != "playing":
                    self._reset_match_inputs()
                    self._reset_snapshot_history()
                self.pid = packet.get("pid", self.pid)
                self.phase = phase
                self.role = packet.get("role", "player" if self.pid in (1, 2) else "spectator")
                self.member_id = packet.get("member_id", self.member_id)
                self.room_code = packet.get("room", self.room_code)
                roster = packet.get("roster")
                if isinstance(roster, list):
                    self.roster = roster
                self.started = True
                self.input_ack = packet.get("input_ack", self.input_ack)
                self.pending_inputs = [item for item in self.pending_inputs if item[0] > self.input_ack]
                ack = packet.get("skill_ack", 0)
                self.skill_ack = max(self.skill_ack, ack)
                self.pending_events = [event for event in self.pending_events if event["n"] > ack]
                self._record_snapshot(packet, time.monotonic())
            elif packet.get("type") == "pong":
                if packet.get("id") != self.client_id:
                    continue
                seq = packet.get("seq")
                if type(seq) is not int:
                    continue
                sent_at = self.pending_pings.pop(seq, None)
                if sent_at is None:
                    continue
                sample_ms = max(0.0, time.monotonic() - sent_at) * 1000.0
                if self.rtt_ms is None:
                    self.rtt_ms = sample_ms
                    self.jitter_ms = 0.0
                else:
                    variation = abs(sample_ms - self.last_rtt_sample_ms)
                    self.jitter_ms += (variation - self.jitter_ms) / 16.0
                    self.rtt_ms += (sample_ms - self.rtt_ms) / 8.0
                self.last_rtt_sample_ms = sample_ms
                continue
            received = packet
        return received

    def close(self):
        try:
            self._send({"type": "leave", "id": self.client_id})
        except OSError:
            pass
        finally:
            self.sock.close()
