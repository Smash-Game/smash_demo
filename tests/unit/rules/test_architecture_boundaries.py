"""開発ポリシー（docs/development-policy.md）に基づく依存境界・規約・整合性の自動検証テスト。"""
import ast
from pathlib import Path
import unittest

from smash_demo.client.presentation.theme import SKILL_COLORS
from smash_demo.shared.protocol.types import CHARACTER_IDS
from smash_demo.shared.rules.characters import CHARACTERS
from smash_demo.shared.simulation.abilities.fixed_skills import _FIXED_SKILL_EFFECTS
from smash_demo.shared.simulation.cpu_ai import _CPU_SKILL_SCORERS


REPO_ROOT = Path(__file__).resolve().parents[3]
SRC_ROOT = REPO_ROOT / "src" / "smash_demo"


def _imported_modules(py_file: Path) -> set[str]:
  tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
  modules: set[str] = set()
  for node in ast.walk(tree):
    if isinstance(node, ast.Import):
      for alias in node.names:
        modules.add(alias.name)
    elif isinstance(node, ast.ImportFrom) and node.module:
      modules.add(node.module)
  return modules


def _assert_no_forbidden_imports(
    test_case: unittest.TestCase, directory: Path, forbidden_prefixes: tuple[str, ...]
) -> None:
  for py_file in directory.rglob("*.py"):
    for mod in _imported_modules(py_file):
      for prefix in forbidden_prefixes:
        test_case.assertFalse(
            mod == prefix or mod.startswith(prefix + "."),
            f"{py_file.relative_to(REPO_ROOT)} imports forbidden module '{mod}'",
        )


class ArchitectureBoundaryTests(unittest.TestCase):
  def test_shared_does_not_import_client_server_or_pygame(self):
    _assert_no_forbidden_imports(
        self,
        SRC_ROOT / "shared",
        (
            "smash_demo.client",
            "smash_demo.server",
            "pygame",
            "socket",
            "main",
            "server",
            "game_logic",
            "protocol",
            "online_net",
            "server_components",
            "key_config",
        ),
    )

  def test_shared_rules_and_model_do_not_import_simulation(self):
    _assert_no_forbidden_imports(
        self,
        SRC_ROOT / "shared" / "rules",
        ("smash_demo.shared.simulation", "smash_demo.shared.protocol"),
    )
    _assert_no_forbidden_imports(
        self,
        SRC_ROOT / "shared" / "model",
        ("smash_demo.shared.simulation",),
    )

  def test_server_does_not_import_client_or_pygame(self):
    _assert_no_forbidden_imports(
        self,
        SRC_ROOT / "server",
        ("smash_demo.client", "pygame", "main"),
    )

  def test_client_does_not_import_server(self):
    _assert_no_forbidden_imports(
        self,
        SRC_ROOT / "client",
        ("smash_demo.server", "server", "server_components"),
    )


class DevelopmentPolicyTests(unittest.TestCase):
  def test_every_character_is_registered_across_rules_protocol_ai_and_ui(self):
    expected = set(CHARACTERS)
    self.assertEqual(expected, set(CHARACTER_IDS))
    self.assertEqual(expected, set(_FIXED_SKILL_EFFECTS))
    self.assertEqual(expected, set(_CPU_SKILL_SCORERS))
    for character in CHARACTERS:
      self.assertIn(character, SKILL_COLORS)

  def test_src_files_parse_cleanly_and_use_no_tab_indentation(self):
    for py_file in SRC_ROOT.rglob("*.py"):
      source = py_file.read_text(encoding="utf-8")
      ast.parse(source, filename=str(py_file))
      for lineno, line in enumerate(source.splitlines(), start=1):
        leading = line[: len(line) - len(line.lstrip())]
        self.assertNotIn(
            "\t",
            leading,
            f"Tab indentation found in {py_file.relative_to(REPO_ROOT)}:{lineno}",
        )

  def test_root_entry_facades_delegate_to_src_package(self):
    for filename in (
        "main.py",
        "server.py",
        "game_logic.py",
        "protocol.py",
        "online_net.py",
        "server_components.py",
        "key_config.py",
    ):
      text = (REPO_ROOT / filename).read_text(encoding="utf-8")
      self.assertIn("smash_demo", text, f"{filename} should delegate to smash_demo")


if __name__ == "__main__":
  unittest.main()
