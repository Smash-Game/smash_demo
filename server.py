"""Authoritative UDP match server. Run: python server.py --host 0.0.0.0 --port 8765"""
import argparse
import ctypes
import json
import math
import os
import secrets
import select
import socket
import time

from game_logic import (CHARACTERS, FIELD_BOTTOM, FIELD_LEFT, FIELD_RIGHT,
                        FIELD_TOP, MAX_SMASH_STOCK,
                        MOUSE_MAX_SPEED_MULTIPLIER, ONLINE_PLAYER_STATE_FIELDS,
                        Ball, Player, determine_winner)
from protocol import (
    Message, MessageType, ProtocolError, UINT32_MAX, decode_message, encode_message,
)
from server_components import (ConnectionManager, InputValidator, MatchManager,
                               RoomManager, SnapshotManager)

TICK_RATE = 60
MAX_PACKET = 4096
ROOM_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
ROOM_CODE_LENGTH = 6
MAX_ROOM_MEMBERS = 8
MATCH_END_DELAY = 3.0


def make_match(teams=None):
    if teams is None:
        teams = (["Power", "Rainbless", "Speed"], ["Power", "Rainbless", "Giant"])
    p1 = Player(1, FIELD_LEFT + 140, (FIELD_TOP + FIELD_BOTTOM) // 2,
                (70, 150, 255), {}, [], None, fixed_team=teams[0])
    p2 = Player(2, FIELD_RIGHT - 140, (FIELD_TOP + FIELD_BOTTOM) // 2,
                (255, 85, 85), {}, [], None, fixed_team=teams[1])
    return [p1, p2], Ball(None)


def player_state(p):
    return [getattr(p, field) for field in ONLINE_PLAYER_STATE_FIELDS]


def ball_state(b):
    return {"x": b.x, "y": b.y, "vx": b.vx, "vy": b.vy,
            "elapsed": b.elapsed, "hit_count": b.hit_count,
            "smash_owner": b.smash_owner, "last_touch_pid": b.last_touch_pid,
            "curve_rate": b.curve_rate, "spin_elapsed": b.spin_elapsed,
            "speed_hit_credit": b.speed_hit_credit,
            "smash_mag_bonus": b.smash_mag_bonus,
            "haste_boost": b.haste_boost, "haste_distance": b.haste_distance,
            "damage_popups": b.damage_popups, "zone_hold_time": b.zone_hold_time,
            "booom_owner": b.booom_owner, "booom_stacks": b.booom_stacks,
            "booom_blast": b.booom_blast}


def main():
    parser = argparse.ArgumentParser(description="Air Hockey Skill Battle online server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--stats", action="store_true",
                        help="Print network and tick statistics periodically")
    parser.add_argument("--stats-interval", type=float, default=10.0,
                        help="Seconds between statistics reports (default: 10)")
    parser.add_argument("--high-resolution-timer", action="store_true",
                        help="Request 1 ms timer resolution on Windows")
    args = parser.parse_args()
    if not math.isfinite(args.stats_interval) or args.stats_interval <= 0:
        parser.error("--stats-interval must be a finite number greater than zero")
    if args.high_resolution_timer and os.name != "nt":
        parser.error("--high-resolution-timer is only available on Windows")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((args.host, args.port))
    sock.setblocking(False)
    print(f"Listening on UDP {args.host}:{args.port} (60 Hz)")

    connection_manager = ConnectionManager()
    room_manager = RoomManager()
    rooms = room_manager.rooms
    endpoint_rooms = room_manager.endpoint_rooms
    next_tick = time.monotonic()
    stats = {"sent_packets": 0, "sent_bytes": 0, "send_errors": 0,
             "received_packets": 0, "received_bytes": 0, "ticks": 0,
             "tick_work_ms": 0.0, "max_tick_work_ms": 0.0,
             "late_ticks": 0, "max_tick_lag_ms": 0.0}
    stats_started = time.monotonic()
    timer_resolution_active = False

    def send_protocol(session, message_type, payload, request_id=None,
                      server_tick=None, cache_request=False):
        message = Message(
            type=message_type,
            seq=connection_manager.next_seq(session),
            payload=payload,
            session_id=session.session_id,
            ack=session.last_received_seq,
            server_tick=server_tick,
            request_id=request_id,
        )
        try:
            data = encode_message(message)
        except ProtocolError as exc:
            if args.stats:
                stats["send_errors"] += 1
            now = time.monotonic()
            if now - session.last_encoding_error >= 5.0:
                print(
                    f"Protocol {message_type.name} to {session.endpoint} "
                    f"could not be encoded: {exc}",
                    flush=True)
                session.last_encoding_error = now
            return None
        try:
            sock.sendto(data, session.endpoint)
            if args.stats:
                stats["sent_packets"] += 1
                stats["sent_bytes"] += len(data)
        except OSError:
            if args.stats:
                stats["send_errors"] += 1
            return None
        if cache_request and request_id is not None:
            connection_manager.cache_response(session, request_id, data)
        return data

    def protocol_status(endpoint, payload, session):
        roster = payload.get("roster", [])
        owner = next((member for member in roster if member.get("owner")), None)
        if owner is None:
            return
        _, room = room_manager.get_for_endpoint(endpoint)
        if (room is not None and payload["phase"] == "playing"
                and session.match_started_id != room["match_id"]):
            start_tick = room["tick"]
            start = {
                "match_id": room["match_id"],
                "rule_set_id": "fixed-skills-v1",
                "server_tick": start_tick,
                "players": [{
                    "player_id": player_id,
                    "character_ids": list(player.fixed_team),
                } for player_id, player in enumerate(room["players"], start=1)],
            }
            send_protocol(
                session, MessageType.MATCH_START, start,
                server_tick=start_tick)
            session.match_started_id = room["match_id"]
        members = [{
            "member_id": member["id"],
            "display_name": member["name"],
            "role": str(member["room_role"]).lower(),
            "ready": member["ready"],
            "in_match": member["in_match"],
        } for member in roster]
        request_id = session.pending_request_id
        pending_type = session.pending_message_type
        status_request_id = (
            request_id if pending_type != MessageType.TEAM_SUBMIT else None
        )
        status_data = send_protocol(
            session,
            MessageType.ROOM_STATUS,
            {
                "room_id": payload["room"],
                "phase": payload["phase"],
                "owner_member_id": owner["id"],
                "self_member_id": payload["member_id"],
                "members": members,
                "last_result": payload.get("last_result", ""),
            },
            request_id=status_request_id,
            cache_request=(
                status_request_id is not None
                and pending_type in (
                    MessageType.ROOM_CREATE, MessageType.ROOM_JOIN,
                    MessageType.ROLE_ASSIGN, MessageType.SELECT_PLAYERS,
                )
            ),
        )
        if (status_data is not None and status_request_id is not None
                and pending_type != MessageType.TEAM_SUBMIT):
            session.pending_request_id = None
            session.pending_message_type = None
        if pending_type == MessageType.TEAM_SUBMIT and request_id is not None:
            room_code, room = room_manager.get_for_endpoint(endpoint)
            client = room["clients"].get(endpoint) if room else None
            accepted = bool(client and client["ready"])
            ack = Message(
                type=MessageType.TEAM_ACK,
                seq=connection_manager.next_seq(session),
                payload={"accepted": accepted},
                session_id=session.session_id,
                ack=session.last_received_seq,
                request_id=request_id,
            )
            data = encode_message(ack)
            try:
                sock.sendto(data, endpoint)
                if args.stats:
                    stats["sent_packets"] += 1
                    stats["sent_bytes"] += len(data)
                connection_manager.cache_response(session, request_id, data)
                session.pending_request_id = None
                session.pending_message_type = None
            except OSError:
                if args.stats:
                    stats["send_errors"] += 1

    def protocol_error_code(message):
        lowered = message.lower()
        if "not found" in lowered:
            return "ROOM_NOT_FOUND"
        if "full" in lowered:
            return "ROOM_FULL"
        if "only the room creator" in lowered:
            return "NOT_AUTHORIZED"
        if "phase" in lowered or "wait for the current match" in lowered:
            return "INVALID_PHASE"
        return "INVALID_INPUT"

    def send(endpoint, payload):
        session = connection_manager.for_endpoint(endpoint)
        if session is not None:
            kind = payload.get("type")
            request_id = session.pending_request_id
            pending_type = session.pending_message_type
            if kind == "status":
                protocol_status(endpoint, payload, session)
                return
            if kind == "error":
                if pending_type == MessageType.TEAM_SUBMIT and request_id is not None:
                    message = Message(
                        type=MessageType.TEAM_ACK,
                        seq=connection_manager.next_seq(session),
                        payload={
                            "accepted": False,
                            "reason": str(payload.get("message", ""))[:256],
                        },
                        session_id=session.session_id,
                        ack=session.last_received_seq,
                        request_id=request_id,
                    )
                    data = encode_message(message)
                    try:
                        sock.sendto(data, endpoint)
                        if args.stats:
                            stats["sent_packets"] += 1
                            stats["sent_bytes"] += len(data)
                        connection_manager.cache_response(session, request_id, data)
                    except OSError:
                        if args.stats:
                            stats["send_errors"] += 1
                    session.pending_request_id = None
                    session.pending_message_type = None
                    return
                error_text = str(payload.get("message", ""))[:256]
                code = payload.get("code") or protocol_error_code(error_text)
                message = Message(
                    type=MessageType.ERROR,
                    seq=connection_manager.next_seq(session),
                    payload={
                        "code": code,
                        "message": error_text,
                        "retryable": False,
                    },
                    session_id=session.session_id,
                    ack=session.last_received_seq,
                    request_id=request_id,
                )
                data = encode_message(message)
                try:
                    sock.sendto(data, endpoint)
                    if args.stats:
                        stats["sent_packets"] += 1
                        stats["sent_bytes"] += len(data)
                    if request_id is not None:
                        connection_manager.cache_response(session, request_id, data)
                except OSError:
                    if args.stats:
                        stats["send_errors"] += 1
                session.pending_request_id = None
                session.pending_message_type = None
                return
            if kind == "pong":
                send_protocol(
                    session, MessageType.PONG,
                    {"ping_seq": payload["seq"]})
                return
            if kind == "snapshot":
                room_code, room = room_manager.get_for_endpoint(endpoint)
                client = room["clients"].get(endpoint) if room else None
                if room is None or client is None:
                    return
                snapshot = SnapshotManager.payload(
                    room, client, payload["tick"], ball_state)
                send_protocol(
                    session, MessageType.SNAPSHOT, snapshot,
                    server_tick=room["tick"])
                if room["phase"] == "finished":
                    end_message = Message(
                        type=MessageType.MATCH_END,
                        seq=connection_manager.next_seq(session),
                        payload={
                            "match_id": room["match_id"],
                            "winner": room.get("winner_pid") or "draw",
                            "reason": room.get("end_reason", "hp_zero"),
                            "server_tick": room["tick"],
                        },
                        session_id=session.session_id,
                        ack=session.last_received_seq,
                        server_tick=room["tick"],
                    )
                    data = encode_message(end_message)
                    try:
                        sock.sendto(data, endpoint)
                        if args.stats:
                            stats["sent_packets"] += 1
                            stats["sent_bytes"] += len(data)
                    except OSError:
                        if args.stats:
                            stats["send_errors"] += 1
                return
            return
        try:
            payload.setdefault("mode", "fixed")
            data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            sock.sendto(data, endpoint)
            if args.stats:
                stats["sent_packets"] += 1
                stats["sent_bytes"] += len(data)
        except OSError:
            if args.stats:
                stats["send_errors"] += 1

    def create_room_code():
        while True:
            code = "".join(secrets.choice(ROOM_ALPHABET) for _ in range(ROOM_CODE_LENGTH))
            if code not in rooms:
                return code

    def room_roster(room):
        return [{"id": client["member_id"], "name": client.get("name", f"Player {client['member_id']}"),
                 "owner": endpoint == room["owner"],
                 "in_match": client["pid"] in (1, 2),
                 "match_pid": client["pid"],
                 "room_role": client["room_role"],
                 "ready": client["ready"]}
                for endpoint, client in sorted(
                    room["clients"].items(), key=lambda item: item[1]["member_id"])]

    def send_status(endpoint, room, client, message):
        phase = room["phase"]
        send(endpoint, {"type": "status", "pid": client["pid"],
                        "started": phase in ("playing", "finished"),
                        "phase": phase, "role": client["role"],
                        "member_id": client["member_id"],
                        "owner": endpoint == room["owner"],
                        "roster": room_roster(room), "last_result": room["last_result"],
                        "room": room["code"], "message": message})

    def broadcast_status(room, message):
        for endpoint, client in list(room["clients"].items()):
            if room["phase"] in ("playing", "finished"):
                client["role"] = "player" if client["pid"] in (1, 2) else "spectator"
            elif room["phase"] == "team_select":
                client["role"] = "team_select" if client["pid"] in (1, 2) else "spectator"
            else:
                client["role"] = "lobby"
            send_status(endpoint, room, client, message)

    def remove_member(room_code, endpoint, message):
        room = rooms.get(room_code)
        if room is None:
            return
        client = room_manager.remove_member(room_code, endpoint)
        if client is None:
            return
        connection_manager.remove(endpoint)
        if room["phase"] == "playing" and client["pid"] in (1, 2):
            room["winner"] = "2P WIN!" if client["pid"] == 1 else "1P WIN!"
            room["winner_pid"] = 2 if client["pid"] == 1 else 1
            room["end_reason"] = "player_left"
            room["last_result"] = room["winner"]
            room["phase"] = "finished"
            room["finished_at"] = time.monotonic()
            room["finished_snapshot_sent"] = False
            room["last_finished_status"] = room["finished_at"]
        elif room["phase"] == "team_select" and client["pid"] in (1, 2):
            room["phase"] = "lobby"
            room["active_members"] = []
            for remaining in room["clients"].values():
                remaining["pid"] = None
                remaining["ready"] = False
        if room["owner"] == endpoint and room["clients"]:
            room["owner"] = min(room["clients"], key=lambda member: room["clients"][member]["member_id"])
        if not room["clients"]:
            return
        broadcast_status(room, message)

    def protocol_error(endpoint, session, code, message, request_id=None):
        response = Message(
            type=MessageType.ERROR,
            seq=connection_manager.next_seq(session) if session else 0,
            payload={
                "code": code,
                "message": message[:256],
                "retryable": False,
            },
            session_id=session.session_id if session else None,
            ack=session.last_received_seq if session else None,
            request_id=request_id,
        )
        data = encode_message(response)
        try:
            sock.sendto(data, endpoint)
            if args.stats:
                stats["sent_packets"] += 1
                stats["sent_bytes"] += len(data)
            if session and request_id is not None:
                connection_manager.cache_response(session, request_id, data)
                session.pending_request_id = None
                session.pending_message_type = None
        except OSError:
            if args.stats:
                stats["send_errors"] += 1

    def handle_protocol(message, endpoint, now):
        if message.type == MessageType.HELLO:
            session = connection_manager.establish(
                endpoint, message.payload["client_nonce"], now)
            if session is None:
                protocol_error(
                    endpoint, None, "SESSION_EXISTS",
                    "This endpoint already has an active session.")
                return True, None
            connection_manager.accept_sequence(session, message.seq)
            send_protocol(
                session,
                MessageType.WELCOME,
                {
                    "session_id": session.session_id,
                    "heartbeat_interval_ms": 500,
                    "timeout_ms": 5000,
                },
            )
            return True, None

        session = connection_manager.get(endpoint, message.session_id)
        if session is None:
            return True, None
        now = time.monotonic()
        connection_manager.touch(session, now)
        request_id = message.request_id
        if request_id is not None:
            cached = connection_manager.cached_response(session, request_id)
            if cached is not None:
                try:
                    sock.sendto(cached, endpoint)
                    if args.stats:
                        stats["sent_packets"] += 1
                        stats["sent_bytes"] += len(cached)
                except OSError:
                    if args.stats:
                        stats["send_errors"] += 1
                return True, None
        if not connection_manager.accept_sequence(session, message.seq):
            return True, None

        if message.type in (
            MessageType.ROOM_CREATE, MessageType.ROOM_JOIN,
            MessageType.ROLE_ASSIGN, MessageType.SELECT_PLAYERS,
            MessageType.TEAM_SUBMIT, MessageType.LEAVE,
        ):
            session.pending_request_id = request_id
            session.pending_message_type = message.type

        payload = message.payload
        if (message.type in (
                MessageType.ROLE_ASSIGN, MessageType.SELECT_PLAYERS,
                MessageType.TEAM_SUBMIT)
                and endpoint not in endpoint_rooms):
            protocol_error(
                endpoint, session, "INVALID_PHASE",
                "Join a room before sending room control messages.",
                request_id)
            return True, None
        if message.type == MessageType.ROOM_CREATE:
            return True, {
                "type": "create_room",
                "id": session.client_id,
                "team": payload["team"],
                "name": payload.get("name", ""),
            }
        if message.type == MessageType.ROOM_JOIN:
            return True, {
                "type": "join",
                "id": session.client_id,
                "team": payload["team"],
                "room": payload["room_code"],
                "name": payload.get("name", ""),
            }
        if message.type == MessageType.ROLE_ASSIGN:
            return True, {
                "type": "set_role",
                "id": session.client_id,
                "member": payload["member_id"],
                "role": payload["role"].upper(),
            }
        if message.type == MessageType.SELECT_PLAYERS:
            return True, {
                "type": "select_players",
                "id": session.client_id,
                "members": payload["member_ids"],
            }
        if message.type == MessageType.TEAM_SUBMIT:
            return True, {
                "type": "team_ready",
                "id": session.client_id,
                "team": payload["character_ids"],
            }
        if message.type == MessageType.LEAVE:
            room_code, room = room_manager.get_for_endpoint(endpoint)
            if room is None:
                connection_manager.remove(endpoint)
                return True, None
            return True, {"type": "leave", "id": session.client_id}
        if message.type == MessageType.PING:
            _, room = room_manager.get_for_endpoint(endpoint)
            client = room["clients"].get(endpoint) if room else None
            if client is not None:
                client["last_seen"] = now
            send_protocol(
                session, MessageType.PONG,
                {"ping_seq": payload["ping_seq"]})
            return True, None
        if message.type == MessageType.HEARTBEAT:
            _, room = room_manager.get_for_endpoint(endpoint)
            client = room["clients"].get(endpoint) if room else None
            if client is not None:
                client["last_seen"] = now
            return True, None
        if message.type == MessageType.INPUT:
            _, room = room_manager.get_for_endpoint(endpoint)
            client = room["clients"].get(endpoint) if room else None
            if client is None:
                protocol_error(
                    endpoint, session, "INVALID_PHASE",
                    "Join a room before sending match input.")
                return True, None
            if room.get("phase") in ("finished", "lobby"):
                client["last_seen"] = now
                return True, None
            try:
                converted = InputValidator.validate(
                    message, session, client, room)
            except ProtocolError as exc:
                protocol_error(
                    endpoint, session, "INVALID_PHASE", str(exc))
                return True, None
            if converted is None:
                return True, None
            converted.update({"type": "input", "id": session.client_id})
            return True, converted

        protocol_error(
            endpoint, session, "INVALID_MESSAGE",
            "Message type is not valid from a client.")
        return True, None

    try:
        if args.high_resolution_timer:
            result = ctypes.windll.winmm.timeBeginPeriod(1)
            if result != 0:
                raise OSError(f"timeBeginPeriod failed with code {result}")
            timer_resolution_active = True
            print("Requested 1 ms Windows timer resolution")
        while True:
            now = time.monotonic()
            timeout = max(0.0, min(0.01, next_tick - now))
            readable, _, _ = select.select([sock], [], [], timeout)
            if readable:
                while True:
                    try:
                        raw, endpoint = sock.recvfrom(MAX_PACKET)
                    except BlockingIOError:
                        break
                    except ConnectionResetError:
                        continue
                    if args.stats:
                        stats["received_packets"] += 1
                        stats["received_bytes"] += len(raw)
                    if raw[:1] == b"{":
                        try:
                            msg = json.loads(raw.decode("utf-8"))
                        except (UnicodeDecodeError, json.JSONDecodeError):
                            continue
                    else:
                        try:
                            protocol_message = decode_message(raw)
                        except ProtocolError:
                            continue
                        consumed, msg = handle_protocol(
                            protocol_message, endpoint, time.monotonic())
                        if consumed and msg is None:
                            continue
                    if not isinstance(msg, dict):
                        continue
                    kind = msg.get("type")
                    room_code = endpoint_rooms.get(endpoint)
                    room = rooms.get(room_code)
                    client = room["clients"].get(endpoint) if room else None
                    if kind == "leave" and client and msg.get("id") == client["id"]:
                        remove_member(room_code, endpoint, "A participant left the room.")
                        continue
                    if kind in ("create_room", "join"):
                        if client:
                            if msg.get("id") != client["id"]:
                                continue
                            client["last_seen"] = time.monotonic()
                            message = {
                                "lobby": "Select two participants to start the next match.",
                                "team_select": "The selected players are choosing their skills.",
                                "playing": "Watching the current match.",
                                "finished": "The match has finished.",
                            }.get(room["phase"], "Connected to the room.")
                            send_status(endpoint, room, client, message)
                            continue
                        team = msg.get("team")
                        if (not isinstance(team, list) or len(team) != 3
                                or any(not isinstance(name, str) or name not in CHARACTERS for name in team)
                                or len(set(team)) != 3):
                            send(endpoint, {"type": "error", "message": "Select three different fixed-skill characters."})
                            continue
                        if kind == "create_room":
                            room_code = create_room_code()
                            room = {"code": room_code, "owner": endpoint, "next_member_id": 1,
                                    "clients": {}, "phase": "lobby", "players": None, "ball": None,
                                    "winner": None, "last_result": "", "finished_at": None,
                                    "winner_pid": None, "end_reason": "hp_zero",
                                    "match_id": None,
                                    "finished_snapshot_sent": False, "last_finished_status": None,
                                    "active_members": [], "tick": 0, "last_waiting_status": 0.0}
                            room_manager.add_room(room_code, room)
                        else:
                            room_code = msg.get("room")
                            if (not isinstance(room_code, str) or len(room_code) != ROOM_CODE_LENGTH
                                    or any(char not in ROOM_ALPHABET for char in room_code)):
                                send(endpoint, {"type": "error", "message": "Enter a valid six-character room code."})
                                continue
                            room = rooms.get(room_code)
                            if room is None:
                                send(endpoint, {"type": "error", "message": "Room not found. Check the code or create a new room."})
                                continue
                        if len(room["clients"]) >= MAX_ROOM_MEMBERS:
                            send(endpoint, {"type": "error", "message": f"Room is full (maximum {MAX_ROOM_MEMBERS} participants)."})
                            continue
                        member_id = room["next_member_id"]
                        room["next_member_id"] += 1
                        raw_name = str(msg.get("name", "")).strip()[:24]
                        display_name = raw_name if raw_name else f"Player {member_id}"
                        client = {"id": msg.get("id"), "member_id": member_id,
                                  "name": display_name,
                                  "pid": None, "role": "lobby", "team": list(team),
                                  "move": [0.0, 0.0], "last_seen": time.monotonic(),
                                  "last_seq": -1, "ack": 0, "events": set(),
                                  "ready": False, "room_role": "spectator"}
                        room_manager.add_member(room_code, room, endpoint, client)
                        print(f"Player {member_id} joined room {room_code} from {endpoint[0]}:{endpoint[1]}")
                        message = {
                            "lobby": "Select two participants to start the next match.",
                            "team_select": "The selected players are choosing their skills.",
                            "playing": "Watching the current match.",
                            "finished": "The match has finished.",
                        }.get(room["phase"], "Connected to the room.")
                        broadcast_status(room, message)
                    elif kind == "set_role" and client:
                        if msg.get("id") != client["id"]:
                            continue
                        client["last_seen"] = time.monotonic()
                        if endpoint != room["owner"]:
                            send(endpoint, {"type": "error", "message": "Only the room creator can assign roles."})
                            continue
                        if room["phase"] != "lobby":
                            send(endpoint, {"type": "error", "message": "Roles can only be changed in the lobby."})
                            continue
                        member_id = msg.get("member")
                        role = msg.get("role")
                        if type(member_id) is not int or role not in ("1P", "2P", "spectator"):
                            send(endpoint, {"type": "error", "message": "Choose a valid participant and role."})
                            continue
                        target = next(
                            (member for member in room["clients"].values()
                             if member["member_id"] == member_id), None)
                        if target is None:
                            send(endpoint, {"type": "error", "message": "That participant is no longer in the room."})
                            continue
                        if role in ("1P", "2P"):
                            for member in room["clients"].values():
                                if member is not target and member["room_role"] == role:
                                    member["room_role"] = "spectator"
                        target["room_role"] = role
                        broadcast_status(room, "Participant roles updated.")
                    elif kind == "select_players" and client:
                        if msg.get("id") != client["id"]:
                            continue
                        client["last_seen"] = time.monotonic()
                        if endpoint != room["owner"]:
                            send(endpoint, {"type": "error", "message": "Only the room creator can start a match."})
                            continue
                        members = msg.get("members")
                        if room["phase"] != "lobby":
                            send(endpoint, {"type": "error", "message": "Wait for the current match to finish."})
                            continue
                        if (not isinstance(members, list) or len(members) != 2
                                or any(type(member_id) is not int for member_id in members)
                                or members[0] == members[1]):
                            send(endpoint, {"type": "error", "message": "Select two different participants."})
                            continue
                        selected = {member["member_id"]: member
                                    for member in room["clients"].values()}
                        if any(member_id not in selected for member_id in members):
                            send(endpoint, {"type": "error", "message": "A selected participant is no longer in the room."})
                            continue
                        if (selected[members[0]]["room_role"] != "1P"
                                or selected[members[1]]["room_role"] != "2P"):
                            send(endpoint, {"type": "error", "message": "Assign one participant to 1P and one to 2P."})
                            continue
                        room["active_members"] = list(members)
                        room["phase"] = "team_select"
                        room["last_waiting_status"] = time.monotonic()
                        for member in room["clients"].values():
                            member["pid"] = None
                            member["move"] = [0.0, 0.0]
                            member["ready"] = False
                        selected[members[0]]["pid"] = 1
                        selected[members[1]]["pid"] = 2
                        broadcast_status(room, "Selected players: choose your three characters.")
                    elif kind == "team_ready" and client:
                        if msg.get("id") != client["id"]:
                            continue
                        client["last_seen"] = time.monotonic()
                        if room["phase"] != "team_select" or client["pid"] not in (1, 2):
                            send(endpoint, {"type": "error", "message": "You are not selected for this match."})
                            continue
                        team = msg.get("team")
                        if (not isinstance(team, list) or len(team) != 3
                                or any(not isinstance(name, str) or name not in CHARACTERS for name in team)
                                or len(set(team)) != 3):
                            send(endpoint, {"type": "error", "message": "Select three different fixed-skill characters."})
                            continue
                        client["team"] = list(team)
                        client["ready"] = True
                        selected_members = sorted(
                            (member for member in room["clients"].values()
                             if member["pid"] in (1, 2)),
                            key=lambda member: member["pid"])
                        if all(member["ready"] for member in selected_members):
                            MatchManager.start(
                                room,
                                [member["team"] for member in selected_members],
                                make_match)
                            for member in room["clients"].values():
                                member["last_seq"] = -1
                                member["ack"] = 0
                                member["events"].clear()
                            room["phase"] = "playing"
                            broadcast_status(room, "Both players are ready. Match started.")
                            print(f"Match started in room {room_code}: Player "
                                  f"{selected_members[0]['member_id']} vs "
                                  f"Player {selected_members[1]['member_id']}")
                        else:
                            broadcast_status(
                                room, f"Player {client['member_id']} is ready. Waiting for the other player.")
                    elif kind == "heartbeat" and client:
                        if msg.get("id") == client["id"]:
                            client["last_seen"] = time.monotonic()
                    elif kind == "ping" and client:
                        if msg.get("id") != client["id"]:
                            continue
                        seq = msg.get("seq")
                        if type(seq) is not int:
                            continue
                        client["last_seen"] = time.monotonic()
                        send(endpoint, {"type": "pong", "id": client["id"], "seq": seq})
                    elif kind == "input" and client:
                        if msg.get("id") != client["id"]:
                            continue
                        client["last_seen"] = time.monotonic()
                        if room["phase"] != "playing" or client["pid"] not in (1, 2):
                            continue
                        try:
                            seq = int(msg.get("seq", -1))
                            move = msg.get("move", [0, 0])
                            dx, dy = float(move[0]), float(move[1])
                            if not math.isfinite(dx) or not math.isfinite(dy):
                                continue
                            magnitude = math.hypot(dx, dy)
                            if magnitude > MOUSE_MAX_SPEED_MULTIPLIER:
                                dx *= MOUSE_MAX_SPEED_MULTIPLIER / magnitude
                                dy *= MOUSE_MAX_SPEED_MULTIPLIER / magnitude
                        except (TypeError, ValueError, IndexError, KeyError, OverflowError):
                            continue
                        if (0 <= seq <= UINT32_MAX
                                and InputValidator.sequence_is_newer(
                                    seq, client["last_seq"])):
                            client["last_seq"] = seq
                            client["move"] = [dx, dy]
                        events = msg.get("events", [])
                        if not isinstance(events, list):
                            continue
                        for event in events:
                            try:
                                event_no, slot = int(event["n"]), int(event["slot"])
                            except (TypeError, ValueError, KeyError, OverflowError):
                                continue
                            if event_no > client["ack"] and slot in range(4) and event_no not in client["events"]:
                                client["events"].add(event_no)
                                room["players"][client["pid"] - 1].use_skill(slot, room["ball"])
                                while client["ack"] + 1 in client["events"]:
                                    client["ack"] += 1
                                    client["events"].discard(client["ack"])

            now = time.monotonic()
            stale_sessions = [
                session.endpoint for session in connection_manager.sessions()
                if session.endpoint not in endpoint_rooms
                and now - session.last_seen > 5.0
            ]
            for endpoint in stale_sessions:
                connection_manager.remove(endpoint)
            if now < next_tick:
                continue
            scheduled_tick = next_tick
            tick_started = time.perf_counter()
            dt = 1.0 / TICK_RATE
            next_tick += 1.0 / TICK_RATE
            if now - next_tick > 0.25:
                next_tick = now

            for room_code, room in list(rooms.items()):
                room["tick"] += 1
                stale_members = [endpoint for endpoint, client in room["clients"].items()
                                 if now - client["last_seen"] > 5.0]
                for endpoint in stale_members:
                    remove_member(room_code, endpoint, "A participant disconnected.")
                    if room_code not in rooms:
                        break
                if room_code not in rooms:
                    continue
                if room["phase"] == "lobby":
                    if now - room["last_waiting_status"] >= 0.5:
                        broadcast_status(room, "Select two participants to start the next match.")
                        room["last_waiting_status"] = now
                    continue
                if room["phase"] == "team_select":
                    if now - room["last_waiting_status"] >= 0.5:
                        broadcast_status(room, "Selected players: choose your three characters.")
                        room["last_waiting_status"] = now
                    continue
                if room["phase"] == "finished" and now - room["finished_at"] >= MATCH_END_DELAY:
                    room["phase"] = "lobby"
                    room["winner"] = None
                    room["winner_pid"] = None
                    room["finished_at"] = None
                    room["finished_snapshot_sent"] = False
                    room["last_finished_status"] = None
                    room["active_members"] = []
                    for client in room["clients"].values():
                        client["pid"] = None
                        client["move"] = [0.0, 0.0]
                        client["ready"] = False
                    broadcast_status(room, f"Match finished ({room['last_result']}). Select the next players.")
                    continue
                if room["phase"] == "finished":
                    if (room["last_finished_status"] is None
                            or now - room["last_finished_status"] >= 0.5):
                        broadcast_status(
                            room, f"Match finished ({room['last_result']}).")
                        room["last_finished_status"] = now
                    if room["finished_snapshot_sent"]:
                        continue

                if room["phase"] == "playing":
                    winner_pid = MatchManager.update(
                        room, dt, determine_winner)
                    if winner_pid is not None:
                        room["winner"] = f"{winner_pid}P WIN!"
                        room["winner_pid"] = winner_pid
                        room["end_reason"] = "hp_zero"
                    if room["winner"] is not None:
                        room["last_result"] = room["winner"]
                        room["phase"] = "finished"
                        room["finished_at"] = now
                        room["finished_snapshot_sent"] = False
                        room["last_finished_status"] = now

                players, ball = room["players"], room["ball"]
                state = {"players": [player_state(player) for player in players],
                         "ball": ball_state(ball), "winner": room["winner"],
                         "max_smash_stock": MAX_SMASH_STOCK, "mode": "fixed"}
                for endpoint, client in room["clients"].items():
                    role = "player" if client["pid"] in (1, 2) else "spectator"
                    send(endpoint, {"type": "snapshot", "pid": client["pid"], "role": role,
                                    "phase": room["phase"], "member_id": client["member_id"],
                                    "room": room_code, "tick": room["tick"],
                                    "skill_ack": client["ack"], "input_ack": client["last_seq"],
                                    "state": state})
                if room["phase"] == "finished":
                    room["finished_snapshot_sent"] = True

            if args.stats:
                tick_work_ms = (time.perf_counter() - tick_started) * 1000.0
                tick_lag_ms = max(0.0, now - scheduled_tick) * 1000.0
                stats["ticks"] += 1
                stats["tick_work_ms"] += tick_work_ms
                stats["max_tick_work_ms"] = max(
                    stats["max_tick_work_ms"], tick_work_ms)
                stats["late_ticks"] += tick_work_ms > 1000.0 / TICK_RATE
                stats["max_tick_lag_ms"] = max(
                    stats["max_tick_lag_ms"], tick_lag_ms)
                stats_elapsed = time.monotonic() - stats_started
                if stats_elapsed >= args.stats_interval:
                    ticks = stats["ticks"]
                    average_tick_ms = stats["tick_work_ms"] / ticks if ticks else 0.0
                    active_rooms = sum(
                        room["phase"] == "playing" for room in rooms.values())
                    print(
                        f"[stats] {stats_elapsed:.1f}s "
                        f"recv={stats['received_packets'] / stats_elapsed:.1f}pps/"
                        f"{stats['received_bytes'] / stats_elapsed / 1024:.1f}KiB/s "
                        f"send={stats['sent_packets'] / stats_elapsed:.1f}pps/"
                        f"{stats['sent_bytes'] / stats_elapsed / 1024:.1f}KiB/s "
                        f"send_errors={stats['send_errors']} "
                        f"tick_avg={average_tick_ms:.3f}ms "
                        f"tick_max={stats['max_tick_work_ms']:.3f}ms "
                        f"late_ticks={stats['late_ticks']}/{ticks} "
                        f"max_lag={stats['max_tick_lag_ms']:.3f}ms "
                        f"active_rooms={active_rooms}",
                        flush=True)
                    for key in stats:
                        stats[key] = 0
                    stats_started = time.monotonic()
    except KeyboardInterrupt:
        print("Server stopped")
    finally:
        if timer_resolution_active:
            result = ctypes.windll.winmm.timeEndPeriod(1)
            if result != 0:
                print(f"Warning: timeEndPeriod failed with code {result}")
        sock.close()


if __name__ == "__main__":
    main()
