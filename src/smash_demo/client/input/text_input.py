"""ユーザー名入力のサニタイズ・文字数制限・バリデーション。"""


def sanitize_username_text(text) -> str:
  return "".join(ch for ch in str(text) if ch >= " " and ch not in "\r\n\t")


def append_username_text(current: str, incoming: str, max_len: int = 24) -> str:
  cleaned = sanitize_username_text(incoming)
  if not cleaned:
    return current
  remaining = max(0, max_len - len(current))
  return current + cleaned[:remaining]


def validate_username(name: str, use_jp: bool, max_len: int = 24) -> tuple[str, str]:
  trimmed = sanitize_username_text(name).strip()[:max_len]
  if not trimmed:
    return "", (
        "1文字以上入力してください" if use_jp else "Enter at least 1 character"
    )
  return trimmed, ""
