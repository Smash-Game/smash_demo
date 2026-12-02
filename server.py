"""Authoritative UDP match server. Run: python server.py --host 0.0.0.0 --port 8765"""
import argparse
import json
import math
import secrets
import select
import socket
import time

import pygame
from main import (Ball, CHARACTERS, FIELD_BOTTOM, FIELD_LEFT, FIELD_RIGHT, FIELD_TOP,
                  MAX_SMASH_STOCK, MOUSE_MAX_SPEED_MULTIPLIER, Player)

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
                (70, 150, 255), {"up": pygame.K_w, "down": pygame.K_s,
                "left": pygame.K_a, "right": pygame.K_d}, [], None, fixed_team=teams[0])
    p2 = Player(2, FIELD_RIGHT - 140, (FIELD_TOP + FIELD_BOTTOM) // 2,
                (255, 85, 85), {"up": pygame.K_i, "down": pygame.K_k,
                "left": pygame.K_j, "right": pygame.K_l}, [], None, fixed_team=teams[1])
    p1.img = p2.img = None
    return [p1, p2], Ball(None)


def player_state(p):
    return {"x": p.x, "y": p.y, "hp": p.hp, "stamina": p.stamina,
            "break_timer": p.break_timer, "hit_cooldown_timer": p.hit_cooldown_timer,
            "power_timer": p.power_timer, "speed_timer": p.speed_timer,
            "skill_cooldown": p.skill_cooldown, "slots": p.slots,
            "deck": p.deck, "sp": p.sp, "sp_flash_timer": p.sp_flash_timer,
            "base_speed": p.base_speed, "attack_growth": p.attack_growth,
            "vx": p.vx, "vy": p.vy, "fixed_team": p.fixed_team,
            "slot_cooldowns": p.slot_cooldowns, "basic_power_timer": p.basic_power_timer,
            "heal_timer": p.heal_timer, "giant_timer": p.giant_timer, "radius": p.radius,
            "dash_timer": p.dash_timer, "dash_direction": p.dash_direction,
            "basic_uses": p.basic_uses, "shields": p.shields}


def ball_state(b):
    return {"x": b.x, "y": b.y, "vx": b.vx, "vy": b.vy,
            "elapsed": b.elapsed, "hit_count": b.hit_count,
            "smash_owner": b.smash_owner, "last_touch_pid": b.last_touch_pid,
            "curve_rate": b.curve_rate, "spin_elapsed": b.spin_elapsed,
            "speed_hit_credit": b.speed_hit_credit}


def main():
    parser = argparse.ArgumentParser(description="Air Hockey Skill Battle online server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((args.host, args.port))
    sock.setblocking(False)
    print(f"Listening on UDP {args.host}:{args.port} (60 Hz)")

    rooms = {}
    endpoint_rooms = {}
    next_tick = time.monotonic()

    def send(endpoint, payload):
        try:
            payload.setdefault("mode", "fixed")
            sock.sendto(json.dumps(payload, separators=(",", ":")).encode("utf-8"), endpoint)
        except OSError:
            pass

    def create_room_code():
        while True:
            code = "".join(secrets.choice(ROOM_ALPHABET) for _ in range(ROOM_CODE_LENGTH))
            if code not in rooms:
                return code

    def room_roster(room):
        return [{"id": client["member_id"], "name": f"Player {client['member_id']}",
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
        client = room["clients"].pop(endpoint, None)
        if client is None:
            return
        endpoint_rooms.pop(endpoint, None)
        if room["phase"] == "playing" and client["pid"] in (1, 2):
            room["winner"] = "2P WIN!" if client["pid"] == 1 else "1P WIN!"
            room["last_result"] = room["winner"]
            room["phase"] = "finished"
            room["finished_at"] = time.monotonic()
        elif room["phase"] == "team_select" and client["pid"] in (1, 2):
            room["phase"] = "lobby"
            room["active_members"] = []
            for remaining in room["clients"].values():
                remaining["pid"] = None
                remaining["ready"] = False
        if room["owner"] == endpoint and room["clients"]:
            room["owner"] = min(room["clients"], key=lambda member: room["clients"][member]["member_id"])
        if not room["clients"]:
            rooms.pop(room_code, None)
            return
        broadcast_status(room, message)

    try:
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
                    try:
                        msg = json.loads(raw.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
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
                                    "active_members": [], "tick": 0, "last_waiting_status": 0.0}
                            rooms[room_code] = room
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
                        client = {"id": msg.get("id"), "member_id": member_id,
                                  "pid": None, "role": "lobby", "team": list(team),
                                  "move": [0.0, 0.0], "last_seen": time.monotonic(),
                                  "last_seq": -1, "ack": 0, "events": set(),
                                  "ready": False, "room_role": "spectator"}
                        room["clients"][endpoint] = client
                        endpoint_rooms[endpoint] = room_code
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
                            room["players"], room["ball"] = make_match(
                                [member["team"] for member in selected_members])
                            for member in room["clients"].values():
                                member["last_seq"] = -1
                                member["ack"] = 0
                                member["events"].clear()
                            room["phase"] = "playing"
                            room["winner"] = None
                            room["last_result"] = ""
                            room["finished_at"] = None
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
                        if seq > client["last_seq"]:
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
            if now < next_tick:
                continue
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
                    room["active_members"] = []
                    for client in room["clients"].values():
                        client["pid"] = None
                        client["move"] = [0.0, 0.0]
                        client["ready"] = False
                    broadcast_status(room, f"Match finished ({room['last_result']}). Select the next players.")
                    continue

                players, ball = room["players"], room["ball"]
                if room["phase"] == "playing":
                    for client in room["clients"].values():
                        if client["pid"] in (1, 2):
                            players[client["pid"] - 1].update(
                                dt, None, ball, move_override=tuple(client["move"]))
                    ball.update(dt, players[0], players[1])
                    if players[0].hp <= 0:
                        room["winner"] = "2P WIN!"
                    elif players[1].hp <= 0:
                        room["winner"] = "1P WIN!"
                    if room["winner"] is not None:
                        room["last_result"] = room["winner"]
                        room["phase"] = "finished"
                        room["finished_at"] = now

                state = {"players": [player_state(player) for player in players],
                         "ball": ball_state(ball), "winner": room["winner"],
                         "max_smash_stock": MAX_SMASH_STOCK, "mode": "fixed"}
                for endpoint, client in room["clients"].items():
                    role = "player" if client["pid"] in (1, 2) else "spectator"
                    send(endpoint, {"type": "snapshot", "pid": client["pid"], "role": role,
                                    "phase": room["phase"], "member_id": client["member_id"],
                                    "room": room_code, "tick": room["tick"],
                                    "skill_ack": client["ack"], "input_ack": client["last_seq"],
                                    "roster": room_roster(room), "state": state})
    except KeyboardInterrupt:
        print("Server stopped")
    finally:
        sock.close()


if __name__ == "__main__":
    main()
