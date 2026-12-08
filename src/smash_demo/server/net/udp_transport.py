"""サーバー用ノンブロッキング UDP ソケット送受信ラッパー（UdpTransport）。"""
import select
import socket

MAX_PACKET = 4096


class UdpTransport:
  """Thin wrapper around a non-blocking IPv4 UDP socket."""

  def __init__(self, host: str, port: int):
    self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    self.sock.bind((host, port))
    self.sock.setblocking(False)

  def poll_packets(self, timeout: float) -> list[tuple[bytes, tuple]]:
    readable, _, _ = select.select([self.sock], [], [], max(0.0, timeout))
    if not readable:
      return []
    packets: list[tuple[bytes, tuple]] = []
    while True:
      try:
        raw, endpoint = self.sock.recvfrom(MAX_PACKET)
      except BlockingIOError:
        break
      except ConnectionResetError:
        continue
      packets.append((raw, endpoint))
    return packets

  def send_bytes(self, data: bytes, endpoint: tuple) -> bool:
    try:
      self.sock.sendto(data, endpoint)
      return True
    except OSError:
      return False

  def close(self) -> None:
    self.sock.close()
