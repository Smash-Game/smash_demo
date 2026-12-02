"""Authoritative UDP match server. Run: python server.py --host 0.0.0.0 --port 8765"""
import argparse
import json
import math
import select
import socket
import time

import pygame
from main import Ball, CHARACTERS, FIELD_BOTTOM, FIELD_LEFT, FIELD_RIGHT, FIELD_TOP, MAX_SMASH_STOCK, Player

TICK_RATE = 60
MAX_PACKET = 4096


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

    clients = {}  # endpoint -> {id, pid, move, last_seen, last_seq, ack, events}
    players, ball = make_match()
    started = False
    winner = None
    next_tick = time.monotonic()
    tick_no = 0

    def send(endpoint, payload):
        try:
            payload.setdefault("mode", "fixed")
            sock.sendto(json.dumps(payload, separators=(",", ":")).encode("utf-8"), endpoint)
        except OSError:
            pass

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
                    try:
                        msg = json.loads(raw.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        continue
                    if not isinstance(msg, dict):
                        continue
                    kind = msg.get("type")
                    if kind == "leave" and endpoint in clients:
                        if not started and msg.get("id") == clients[endpoint]["id"]:
                            clients.pop(endpoint, None)
                            for index, current in enumerate(sorted(clients.values(), key=lambda c: c["pid"]), 1):
                                current["pid"] = index
                        continue
                    if kind == "join":
                        client = clients.get(endpoint)
                        if client is None:
                            team = msg.get("team")
                            if (not isinstance(team, list) or len(team) != 3
                                    or any(not isinstance(name, str) or name not in CHARACTERS for name in team)
                                    or len(set(team)) != 3):
                                send(endpoint, {"type": "error", "message": "Select three different fixed-skill characters."})
                                continue
                            if len(clients) >= 2 or (started and winner is not None):
                                send(endpoint, {"type": "error", "message": "Match is full. Restart the server for a new match."})
                                continue
                            pid = len(clients) + 1
                            client = {"id": msg.get("id"), "pid": pid, "team": list(team), "move": [0.0, 0.0],
                                      "last_seen": time.monotonic(), "last_seq": -1,
                                      "ack": 0, "events": set(), "rematch": False}
                            clients[endpoint] = client
                            print(f"Player {pid} joined from {endpoint[0]}:{endpoint[1]}")
                        elif msg.get("id") != client["id"]:
                            continue
                        client["last_seen"] = time.monotonic()
                        if len(clients) == 2 and not started:
                            ordered = sorted(clients.values(), key=lambda c: c["pid"])
                            players, ball = make_match([c["team"] for c in ordered])
                            started = True
                            print("Match started")
                        send(endpoint, {"type": "status", "pid": client["pid"],
                                        "started": started,
                                        "message": "Match found" if started else "Waiting for opponent..."})
                    elif kind == "input" and endpoint in clients:
                        client = clients[endpoint]
                        if msg.get("id") != client["id"]:
                            continue
                        client["last_seen"] = time.monotonic()
                        try:
                            seq = int(msg.get("seq", -1))
                            move = msg.get("move", [0, 0])
                            dx, dy = float(move[0]), float(move[1])
                            if not math.isfinite(dx) or not math.isfinite(dy):
                                continue
                            dx, dy = max(-1.0, min(1.0, dx)), max(-1.0, min(1.0, dy))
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
                                players[client["pid"] - 1].use_skill(slot, ball)
                                while client["ack"] + 1 in client["events"]:
                                    client["ack"] += 1
                    elif kind == "rematch" and endpoint in clients and started and winner is not None:
                        if msg.get("id") != clients[endpoint]["id"]:
                            continue
                        clients[endpoint]["last_seen"] = time.monotonic()
                        clients[endpoint]["rematch"] = True
                        send(endpoint, {"type": "status", "pid": clients[endpoint]["pid"],
                                        "started": False, "message": "Waiting for opponent to rematch..."})
                        if all(client["rematch"] for client in clients.values()):
                            ordered = sorted(clients.values(), key=lambda c: c["pid"])
                            players, ball = make_match([c["team"] for c in ordered])
                            winner = None
                            for client in clients.values():
                                client["rematch"] = False
                                client["move"] = [0.0, 0.0]
                            print("Rematch started")

            now = time.monotonic()
            if now < next_tick:
                continue
            dt = 1.0 / TICK_RATE
            tick_no += 1
            next_tick += 1.0 / TICK_RATE
            if now - next_tick > 0.25:
                next_tick = now

            # Keep the first player's queue ordering stable if packet arrival order varies.
            if len(clients) == 2:
                ordered = sorted(clients.values(), key=lambda c: c["pid"])
                for p, client in zip(players, ordered):
                    if now - client["last_seen"] > 5.0:
                        continue
                    p.update(dt, None, ball, move_override=tuple(client["move"]))
                if started and winner is None:
                    ball.update(dt, players[0], players[1])
                    if players[0].hp <= 0:
                        winner = "2P WIN!"
                    elif players[1].hp <= 0:
                        winner = "1P WIN!"

                state = {"players": [player_state(p) for p in players],
                         "ball": ball_state(ball), "winner": winner,
                         "max_smash_stock": MAX_SMASH_STOCK, "mode": "fixed"}
                disconnected = any(now - client["last_seen"] > 5.0 for client in clients.values())
                for endpoint, client in clients.items():
                    if disconnected:
                        send(endpoint, {"type": "status", "pid": client["pid"],
                                        "started": False, "message": "Opponent disconnected"})
                    elif winner is not None and client["rematch"]:
                        send(endpoint, {"type": "status", "pid": client["pid"],
                                        "started": False, "message": "Waiting for opponent to rematch..."})
                    else:
                        send(endpoint, {"type": "snapshot", "pid": client["pid"],
                                        "skill_ack": client["ack"], "input_ack": client["last_seq"],
                                        "tick": tick_no, "state": state})
            elif clients:
                for endpoint, client in clients.items():
                    send(endpoint, {"type": "status", "pid": client["pid"],
                                    "started": False, "message": "Waiting for opponent..."})
    except KeyboardInterrupt:
        print("Server stopped")
    finally:
        sock.close()


if __name__ == "__main__":
    main()
