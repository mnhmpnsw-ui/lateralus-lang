"""
tests/test_package_manager_1444.py
Regression tests for issue #1444 — `lateralus add --dev --path` drops the
local path from lateralus.toml.

Covers the reporter's CLI scenario end-to-end, the API-level round-trip,
the regular-dependency control, git sources, and bare-version stability.
"""

import os
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from lateralus_lang.package_manager import Dependency, ProjectManifest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _run(*args, cwd):
    return subprocess.run(
        [sys.executable, "-m", "lateralus_lang", *args],
        cwd=cwd, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(REPO_ROOT)},
    )


class TestReporterScenario:
    """The exact CLI flow from the issue."""

    def test_dev_add_keeps_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            assert _run("init", "demo", cwd=tmp).returncode == 0
            assert _run("init", "fixtures", cwd=tmp).returncode == 0
            demo = tmp / "demo"
            r = _run("add", "fixtures", "--dev", "--path", "../fixtures", cwd=demo)
            assert r.returncode == 0, r.stderr
            assert "Added fixtures@*" in r.stdout

            manifest = tomllib.loads((demo / "lateralus.toml").read_text())
            entry = manifest["dev-dependencies"]["fixtures"]
            # the issue expected a table with both fields
            assert entry == {"version": "*", "path": "../fixtures"}, entry


class TestRoundTrip:
    """API level: parse -> serialize -> parse keeps dev sources."""

    def _manifest_with_dev(self, dep):
        m = ProjectManifest(name="demo")
        m.dev_dependencies[dep.name] = dep
        return m

    def test_dev_path_round_trip(self):
        m = self._manifest_with_dev(
            Dependency(name="fixtures", version="*", path="../fixtures"))
        text = m.to_toml()
        assert 'path = "../fixtures"' in text
        # parse back through the project's own parser
        m2 = ProjectManifest._from_data(parse_toml_text(text))
        dep = m2.dev_dependencies["fixtures"]
        assert dep.path == "../fixtures"
        assert dep.version == "*"

    def test_dev_git_round_trip(self):
        m = self._manifest_with_dev(
            Dependency(name="thing", version="^1.0", git="https://example.com/x.git"))
        text = m.to_toml()
        assert 'git = "https://example.com/x.git"' in text
        m2 = ProjectManifest._from_data(parse_toml_text(text))
        dep = m2.dev_dependencies["thing"]
        assert dep.git == "https://example.com/x.git"
        assert dep.version == "^1.0"

    def test_dev_bare_version_unchanged(self):
        m = self._manifest_with_dev(Dependency(name="pytest", version="^8.0"))
        text = m.to_toml()
        assert 'pytest = "^8.0"' in text
        assert "path" not in text.split("[dev-dependencies]")[1].split("[")[0]


class TestControl:
    """The regular-dependency behavior is unchanged."""

    def test_regular_add_keeps_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            assert _run("init", "demo", cwd=tmp).returncode == 0
            assert _run("init", "fixtures", cwd=tmp).returncode == 0
            demo = tmp / "demo"
            r = _run("add", "fixtures", "--path", "../fixtures", cwd=demo)
            assert r.returncode == 0, r.stderr
            manifest = tomllib.loads((demo / "lateralus.toml").read_text())
            assert manifest["dependencies"]["fixtures"] == {
                "version": "*", "path": "../fixtures"}


def parse_toml_text(text):
    """Parse with the project's own TOML parser (as from_toml does)."""
    from lateralus_lang.package_manager import parse_toml
    return parse_toml(text)
