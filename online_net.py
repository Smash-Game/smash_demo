"""Small UDP client for low-latency online matches."""
import json
import socket
import time
import uuid


class OnlineClient:
    def __init__(self, address, team=None):
        host, sep, port = address.rpartition(":")
        if not sep or not host:
            raise ValueError("Server address must be host:port")
        port = int(port)
        if not 1 <= port <= 65535:
            raise ValueError("Server port must be between 1 and 65535")
        self.server = (socket.gethostbyname(host), port)
        self.team = list(team) if team is not None else ["Power", "Rainbless", "Speed"]
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setblocking(False)
        self.client_id = uuid.uuid4().hex
        self.pid = None
        self.started = False
        self.last_join = 0.0
        self.seq = 0
        self.event_seq = 0
        self.pending_events = []
        self.pending_inputs = []
        self.input_ack = 0
        self.last_tick = -1
        self.held_skills = set()
        self.latest = None
        self.rematch_pending = False
        self.skill_ack = 0
        self.last_received = time.monotonic()

    def start(self):
        self._send({"type": "join", "id": self.client_id, "team": self.team})
        self.last_join = time.monotonic()

    def _send(self, payload):
        self.sock.sendto(json.dumps(payload, separators=(",", ":")).encode("utf-8"), self.server)

    def send_input(self, move, skill_indices, dt=0.0):
        now = time.monotonic()
        if not self.started:
            if now - self.last_join > 0.5:
                if self.rematch_pending:
                    self._send({"type": "rematch", "id": self.client_id})
                else:
                    self._send({"type": "join", "id": self.client_id, "team": self.team})
                self.last_join = now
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

    def request_rematch(self):
        self.started = False
        self.rematch_pending = True
        self.pending_inputs.clear()
        self.pending_events.clear()
        self.event_seq = self.skill_ack
        self.held_skills.clear()
        self.last_join = 0.0
        self._send({"type": "rematch", "id": self.client_id})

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
                self.pid = packet.get("pid", self.pid)
                self.started = bool(packet.get("started"))
            elif packet.get("type") == "snapshot":
                if self.rematch_pending and packet.get("state", {}).get("winner"):
                    continue
                tick_no = packet.get("tick", -1)
                if tick_no <= self.last_tick:
                    continue
                self.last_tick = tick_no
                self.pid = packet.get("pid", self.pid)
                self.started = True
                self.rematch_pending = False
                self.input_ack = packet.get("input_ack", self.input_ack)
                self.pending_inputs = [item for item in self.pending_inputs if item[0] > self.input_ack]
                ack = packet.get("skill_ack", 0)
                self.skill_ack = max(self.skill_ack, ack)
                self.pending_events = [event for event in self.pending_events if event["n"] > ack]
            received = packet
        return received

    def close(self):
        try:
            self._send({"type": "leave", "id": self.client_id})
        except OSError:
            pass
        finally:
            self.sock.close()
