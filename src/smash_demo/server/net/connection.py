"""クライアントセッション（ClientSession）とシーケンス・request_id重複排除管理（ConnectionManager）。"""
from collections import OrderedDict
from dataclasses import dataclass, field
import secrets

from smash_demo.shared.protocol import MessageType


@dataclass
class ClientSession:
  endpoint: tuple
  session_id: bytes
  client_nonce: bytes
  client_id: str
  last_seen: float
  send_seq: int = 0
  last_received_seq: int | None = None
  pending_request_id: bytes | None = None
  pending_message_type: MessageType | None = None
  match_started_id: bytes | None = None
  last_encoding_error: float = 0.0
  request_cache: OrderedDict = field(default_factory=OrderedDict)


class ConnectionManager:
  def __init__(self):
    self._by_endpoint = {}
    self._by_session_id = {}

  def establish(self, endpoint, client_nonce, now):
    existing = self._by_endpoint.get(endpoint)
    if existing is not None:
      if existing.client_nonce == client_nonce:
        existing.last_seen = now
        return existing
      return None
    session = ClientSession(
        endpoint=endpoint,
        session_id=secrets.token_bytes(16),
        client_nonce=client_nonce,
        client_id=secrets.token_hex(16),
        last_seen=now,
    )
    self._by_endpoint[endpoint] = session
    self._by_session_id[session.session_id] = session
    return session

  def get(self, endpoint, session_id):
    session = self._by_session_id.get(session_id)
    if session is None or session.endpoint != endpoint:
      return None
    return session

  def for_endpoint(self, endpoint):
    return self._by_endpoint.get(endpoint)

  def touch(self, session, now):
    session.last_seen = now

  def remove(self, endpoint):
    session = self._by_endpoint.pop(endpoint, None)
    if session is not None:
      self._by_session_id.pop(session.session_id, None)
    return session

  def sessions(self):
    return tuple(self._by_endpoint.values())

  def next_seq(self, session):
    session.send_seq = (session.send_seq + 1) & 0xFFFFFFFF
    return session.send_seq

  def accept_sequence(self, session, seq):
    previous = session.last_received_seq
    if previous is not None:
      difference = (seq - previous) & 0xFFFFFFFF
      if difference == 0 or difference >= 0x80000000:
        return False
    session.last_received_seq = seq
    return True

  def cache_response(self, session, request_id, packet):
    session.request_cache[request_id] = packet
    session.request_cache.move_to_end(request_id)
    while len(session.request_cache) > 64:
      session.request_cache.popitem(last=False)

  @staticmethod
  def cached_response(session, request_id):
    return session.request_cache.get(request_id)
