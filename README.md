# Air Hockey Skill Battle

## Online play

Online matches use an authoritative Python UDP server. The server runs the game simulation at 60 Hz; clients send movement and skill inputs and receive state snapshots. Local movement is predicted on the client while scoring, ball collisions, stamina and skills remain server controlled.

### Start the server

Install the dependency, then run this on the computer that will host the match:

```powershell
python -m pip install -r requirements.txt
python server.py --host 0.0.0.0 --port 8765
```

Allow inbound UDP traffic on port `8765` in the host firewall. Players on the same network can connect to the host's local IP. For players over the internet, the host also needs a public IP or a VPS, plus UDP port forwarding from the router when hosting at home.

### Join a match

Install the dependency on each player computer and launch the game with the server address:

```powershell
python main.py --online --server 203.0.113.10:8765
```

Replace the example address with the host's IP address. Press Space or Enter; the first player waits until the second player joins. Player 1 uses WASD and keys 1–4; Player 2 uses IJKL and keys 7–0. Press R after a match to request a rematch; both players must request it.

To use the in-game mode toggle, launch with `python main.py`, press O to select online mode, then Space or Enter. The server defaults to `127.0.0.1:8765`; set `SMASH_SERVER` or pass `--server host:port` to choose another address.

Online mode uses UDP and does not provide matchmaking, accounts, or encryption. Internet latency depends on the players' network routes and cannot be made zero by the game. The client predicts local movement to reduce the perceived delay; the server decides hits and scores.
