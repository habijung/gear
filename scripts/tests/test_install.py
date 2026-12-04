"""Install regression tests using an isolated repository and HOME."""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


INSTALLER = Path(__file__).resolve().parents[1] / "install.sh"


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.repo = self.root / "gear"
        self.home = self.root / "home"
        self.repo.mkdir()
        self.home.mkdir()
        (self.repo / "scripts").mkdir()
        shutil.copyfile(INSTALLER, self.repo / "scripts/install.sh")
        shutil.copyfile(INSTALLER.parent / "pi_packages.py", self.repo / "scripts/pi_packages.py")
        shutil.copyfile(INSTALLER.parent / "gear_setup.py", self.repo / "scripts/gear_setup.py")
        manifest = INSTALLER.parent.parent / "agents/pi/packages.txt"
        target = self.repo / "agents/pi/packages.txt"
        target.parent.mkdir(parents=True)
        shutil.copyfile(manifest, target)
        self.package_sources = [line for line in manifest.read_text().splitlines()
                                if line and not line.startswith("#")]
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.pi_log = self.root / "pi-calls.jsonl"
        fake_pi = self.bin / "pi"
        # A shebang cannot quote a path with spaces (e.g. Xcode's Python), so a
        # shell wrapper pins this interpreter without depending on PATH.
        fake_pi.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} \"$0.py\" \"$@\"\n")
        Path(f"{fake_pi}.py").write_text('''import json
import os
from pathlib import Path
import sys

command, source = sys.argv[1:]
with open(os.environ["FAKE_PI_LOG"], "a") as log:
    log.write(json.dumps({"args": sys.argv[1:], "cwd": os.getcwd()}) + "\\n")
if os.environ.get("FAKE_PI_FAIL") == source:
    sys.exit(2)
if os.environ.get("FAKE_PI_NOOP"):
    sys.exit(0)
agent = Path(os.environ.get("PI_CODING_AGENT_DIR", str(Path.home() / ".pi/agent")))
settings = agent / "settings.json"
settings.parent.mkdir(parents=True, exist_ok=True)
data = json.loads(settings.read_text()) if settings.exists() else {}
packages = data.setdefault("packages", [])
if not any((p.get("source") if isinstance(p, dict) else p) == source for p in packages):
    packages.append(source)
settings.write_text(json.dumps(data))
name = source[4:]
package = agent / "npm/node_modules" / name / "package.json"
package.parent.mkdir(parents=True, exist_ok=True)
package.write_text(json.dumps({"name": name, "version": "2.0.0"}))
''')
        fake_pi.chmod(0o755)
        (self.repo / "gear.sh").write_text("# Isolated alias fixture\n")
        self.skills = ("gear-example", "gear-other")
        for name in self.skills:
            source = self.repo / "skills" / name
            source.mkdir(parents=True)
            (source / "SKILL.md").write_text("# Fixture\n")
        for relative, content in (
            ("agents/claude/gear-status-line.sh", "#!/usr/bin/env bash\n"),
            ("agents/opencode/plugins/cmux-notify.js", "// Fixture plugin\n"),
        ):
            source = self.repo / relative
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text(content)
        # Apple's Python caches bytecode under $HOME/Library unless this is set.
        self.env = dict(os.environ, HOME=str(self.home), SHELL="/bin/zsh", PYTHONDONTWRITEBYTECODE="1")
        for name in ("PI_CODING_AGENT_DIR", "PI_OFFLINE", "FAKE_PI_FAIL", "FAKE_PI_NOOP"):
            self.env.pop(name, None)
        self.env["PATH"] = str(self.bin) + os.pathsep + os.environ["PATH"]
        self.env["FAKE_PI_LOG"] = str(self.pi_log)
        self.shell = "bash"

    def shell_env(self):
        env = self.env.copy()
        for name in ("BASH_ENV", "ENV", "ZDOTDIR"):
            env.pop(name, None)
        return env

    def install(self, *args):
        return subprocess.run(
            [self.shell, "scripts/install.sh", *args], cwd=self.repo,
            env=self.shell_env(), input="", text=True, capture_output=True, timeout=15,
        )

    def successful_install(self, *args):
        result = self.install(*args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def assert_skills(self, base):
        for name in self.skills:
            link = self.home / base / "skills" / name
            self.assertTrue(link.is_symlink(), str(link))
            self.assertEqual(os.readlink(link), str(self.repo / "skills" / name))

    def prepare_claude(self):
        # The installer expects the Claude CLI to have created its directory.
        directory = self.home / ".claude"
        directory.mkdir(exist_ok=True)
        (directory / "settings.json").write_text("{}\n")

    def legacy_links(self):
        links = {}
        for agent, base in (("agy", ".gemini"), ("opencode", ".config/opencode")):
            directory = self.home / base / "skills"
            directory.mkdir(parents=True, exist_ok=True)
            link = directory / "gear-example"
            link.symlink_to(self.repo / "skills/gear-example")
            (directory / "unrelated.txt").write_text("Keep this file\n")
            links[agent] = link
        return links

    def gear_alias(self):
        return rf"\builtin \source {self.repo}/gear.sh"

    def check_inherited_startup_isolation(self):
        alternate_home = self.root / "alternate-home"
        alternate_home.mkdir()
        startup_directory = self.root / "startup"
        startup_directory.mkdir()
        sentinel = self.root / "startup-ran"
        startup = startup_directory / ".zshenv"
        startup.write_text(
            f'export HOME="{alternate_home}"\n'
            f'touch "{sentinel}"\n'
        )
        inherited = {
            "BASH_ENV": str(startup),
            "ENV": str(startup),
            "ZDOTDIR": str(startup_directory),
        }
        with patch.dict(os.environ, inherited):
            self.env.update(inherited)
            self.successful_install("pi")
        self.assertFalse(sentinel.exists(), "Inherited startup script was executed")
        self.assertEqual(list(alternate_home.iterdir()), [])
        self.assert_skills(".agents")
        self.assertIn(
            self.gear_alias(), (self.home / ".zshrc").read_text(),
        )
        for name, value in inherited.items():
            self.assertEqual(self.env[name], value)

    def test_bash_ignores_inherited_startup_configuration(self):
        self.check_inherited_startup_isolation()

    @unittest.skipUnless(shutil.which("zsh"), "zsh is not installed")
    def test_zsh_ignores_inherited_startup_configuration(self):
        self.shell = "zsh"
        self.check_inherited_startup_isolation()

    def test_pi_uses_shared_skills_without_agent_specific_directories(self):
        output = self.successful_install("pi")
        self.assert_skills(".agents")
        self.assertIn("[pi]", output)
        self.assertNotIn("Unknown agent", output)
        for relative in (".pi/agent/skills", ".pi/.agents", ".claude", ".gemini", ".config/opencode"):
            self.assertFalse((self.home / relative).exists(), relative)
        rc = (self.home / ".zshrc").read_text()
        self.assertIn(self.gear_alias(), rc)

    def test_pi_reinstallation_keeps_existing_links_and_alias_registration(self):
        self.successful_install("pi")
        links = [self.home / ".agents/skills" / name for name in self.skills]
        inodes = [link.lstat().st_ino for link in links]
        rc = (self.home / ".zshrc").read_text()
        output = self.successful_install("pi")
        self.assertEqual([link.lstat().st_ino for link in links], inodes)
        self.assertEqual((self.home / ".zshrc").read_text(), rc)
        self.assertEqual(output.count("already symlinked"), len(self.skills))

    def test_pi_reuses_opencode_installation_without_changing_its_plugin(self):
        self.successful_install("opencode")
        skill = self.home / ".agents/skills/gear-example"
        plugin = self.home / ".config/opencode/plugins/cmux-notify.js"
        before = (skill.lstat().st_ino, plugin.lstat().st_ino, os.readlink(plugin))
        self.successful_install("pi")
        self.assertEqual(
            (skill.lstat().st_ino, plugin.lstat().st_ino, os.readlink(plugin)), before,
        )
        self.assert_skills(".agents")
        self.assertTrue((self.home / ".pi/agent/settings.json").is_file())

    def test_opencode_and_pi_share_links_in_either_selection_order(self):
        for agents in (("opencode", "pi"), ("pi", "opencode")):
            with self.subTest(agents=agents):
                self.home = self.root / f"home-{agents[0]}"
                self.home.mkdir()
                self.env["HOME"] = str(self.home)
                output = self.successful_install(*agents)
                self.assert_skills(".agents")
                self.assertIn("[pi]", output)
                self.assertIn("[opencode]", output)
                self.assertTrue((self.home / ".config/opencode/plugins/cmux-notify.js").is_symlink())
                self.assertTrue((self.home / ".pi/agent/settings.json").is_file())

    def test_default_installation_includes_pi_and_existing_agent_resources(self):
        self.prepare_claude()
        output = self.successful_install()
        self.assertIn("Defaulting to: claude, agy, opencode, pi", output)
        self.assertIn("[pi]", output)
        self.assert_skills(".claude")
        self.assert_skills(".agents")
        self.assertTrue((self.home / ".claude/gear-status-line.sh").is_symlink())
        settings = json.loads((self.home / ".claude/settings.json").read_text())
        self.assertEqual(settings["statusLine"]["type"], "command")
        self.assertFalse((self.home / ".gemini").exists())
        self.assertTrue((self.home / ".config/opencode/plugins/cmux-notify.js").is_symlink())
        self.assertTrue((self.home / ".pi/agent/settings.json").is_file())
        check = self.successful_install("--check")
        self.assertIn("[pi] Skills directory exists:", check)
        self.assertIn("All systems nominal!", check)

    def test_existing_agents_remain_individually_installable(self):
        for agent in ("claude", "agy", "opencode"):
            with self.subTest(agent=agent):
                self.home = self.root / f"home-{agent}"
                self.home.mkdir()
                self.env["HOME"] = str(self.home)
                if agent == "claude":
                    self.prepare_claude()
                output = self.successful_install(agent)
                self.assert_skills(".claude" if agent == "claude" else ".agents")
                self.assertNotIn("[pi]", output)
                if agent == "claude":
                    self.assertFalse((self.home / ".gemini").exists())
                    self.assertFalse((self.home / ".config/opencode").exists())
                elif agent == "agy":
                    # agy reads the shared skills path; nothing goes under ~/.gemini.
                    self.assertFalse((self.home / ".gemini").exists())
                else:
                    self.assertTrue((self.home / ".config/opencode/plugins/cmux-notify.js").is_symlink())

    def test_pi_installation_preserves_both_legacy_agent_skill_paths(self):
        links = self.legacy_links()
        inodes = {agent: link.lstat().st_ino for agent, link in links.items()}
        self.successful_install("pi")
        for agent, link in links.items():
            self.assertTrue(link.is_symlink(), agent)
            self.assertEqual(link.lstat().st_ino, inodes[agent])
            self.assertEqual((link.parent / "unrelated.txt").read_text(), "Keep this file\n")

    def test_legacy_cleanup_only_applies_to_selected_agent(self):
        for selected in ("agy", "opencode"):
            with self.subTest(selected=selected):
                links = self.legacy_links()
                self.successful_install(selected)
                for agent, link in links.items():
                    self.assertEqual(link.is_symlink(), agent != selected)
                    self.assertTrue((link.parent / "unrelated.txt").is_file())
                # Reset only these fixture links for the next selection.
                for link in links.values():
                    if link.is_symlink():
                        link.unlink()

    def test_default_installation_still_cleans_both_legacy_paths(self):
        self.prepare_claude()
        links = self.legacy_links()
        self.successful_install()
        for link in links.values():
            self.assertFalse(link.is_symlink())
            self.assertTrue((link.parent / "unrelated.txt").is_file())

    def test_diagnostics_show_pi_without_creating_missing_agent_directories(self):
        self.successful_install("pi")
        result = self.install("--check")
        output = result.stdout
        self.assertIn("[pi] Skills directory exists:", output)
        self.assertIn(str(self.home / ".agents/skills"), output)
        pi_section = output.split("[pi] Skills directory exists:", 1)[1]
        for name in self.skills:
            self.assertIn(f"{name}: Symlinked correctly", pi_section)
        # The recorded agent list limits diagnosis to Pi on this machine.
        self.assertEqual(result.returncode, 0, output + result.stderr)
        self.assertIn("Using recorded agents", output)
        self.assertIn("All systems nominal!", output)
        for relative in (".claude", ".gemini", ".config/opencode"):
            self.assertFalse((self.home / relative).exists(), relative)

    def test_diagnostics_without_record_still_cover_every_agent(self):
        self.successful_install("pi")
        (self.home / ".config/gear/agents").unlink()
        result = self.install("--check")
        # Without a record, --check remains a full-environment diagnostic.
        self.assertGreater(result.returncode, 0)
        self.assertNotIn("Using recorded agents", result.stdout)
        self.assertNotIn("All systems nominal!", result.stdout)

    def test_explicit_check_agents_override_the_record(self):
        self.successful_install("pi")
        result = self.install("--check", "claude")
        self.assertGreater(result.returncode, 0)
        self.assertNotIn("[pi]", result.stdout)
        self.assertNotIn("Using recorded agents", result.stdout)
        self.assertEqual(self.install("--check", "codex").returncode, 1)

    def test_install_appends_agents_and_reuses_the_record(self):
        self.successful_install("pi")
        self.successful_install("agy", "pi")
        record = self.home / ".config/gear/agents"
        self.assertEqual(record.read_text(), "pi\nagy\n")
        output = self.successful_install()
        self.assertIn("Using recorded agents", output)
        self.assertNotIn("Defaulting to", output)
        self.assertFalse((self.home / ".config/opencode").exists())
        self.assertEqual(record.read_text(), "pi\nagy\n")

    def test_gemini_is_rejected_with_a_hint_to_use_agy(self):
        result = self.install("gemini")
        self.assertEqual(result.returncode, 1)
        self.assertIn("use agy instead of gemini", result.stdout)
        record = self.home / ".config/gear/agents"
        record.parent.mkdir(parents=True)
        record.write_text("gemini\n")
        result = self.install("--check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("change gemini to agy", result.stdout)
        self.assertFalse((self.home / ".gemini").exists())

    def test_recorded_list_ignores_comments_and_rejects_unknown_agents(self):
        record = self.home / ".config/gear/agents"
        record.parent.mkdir(parents=True)
        record.write_text("# This PC\n\npi\n")
        self.successful_install()
        self.assertEqual(record.read_text(), "# This PC\npi\n")
        self.assertFalse((self.home / ".gemini").exists())
        record.write_text("pi\ncodex\n")
        result = self.install("--check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Unknown agent in", result.stdout)

    def test_record_merge_normalizes_hand_edited_lines(self):
        record = self.home / ".config/gear/agents"
        record.parent.mkdir(parents=True)
        record.write_bytes(b"  agy \r\npi")
        check = self.install("--check")
        self.assertIn("Using recorded agents from", check.stdout)
        self.assertIn("agy pi", check.stdout)
        self.successful_install("opencode")
        self.assertEqual(record.read_text(), "agy\npi\nopencode\n")

    def test_comment_only_record_falls_back_to_every_agent(self):
        record = self.home / ".config/gear/agents"
        record.parent.mkdir(parents=True)
        record.write_text("# nothing yet\n")
        result = self.install("--check")
        self.assertNotIn("Using recorded agents", result.stdout)
        self.assertGreater(result.returncode, 0)

    def test_record_failures_warn_on_write_and_stop_on_read(self):
        (self.home / ".config").mkdir()
        (self.home / ".config/gear").write_text("not a directory\n")
        output = self.successful_install("opencode")
        self.assertIn("Could not record agents", output)
        (self.home / ".config/gear").unlink()
        (self.home / ".config/gear/agents").mkdir(parents=True)
        result = self.install("--check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cannot read agent record", result.stdout)

    def test_symlinked_record_stays_a_symlink(self):
        target = self.root / "dotfiles/agents"
        target.parent.mkdir()
        target.write_text("pi\n")
        record = self.home / ".config/gear/agents"
        record.parent.mkdir(parents=True)
        record.symlink_to(target)
        self.successful_install("opencode")
        self.assertTrue(record.is_symlink())
        self.assertEqual(target.read_text(), "pi\nopencode\n")

    def test_diagnostics_report_broken_shared_link_for_pi(self):
        self.prepare_claude()
        self.successful_install()
        link = self.home / ".agents/skills/gear-example"
        link.unlink()
        link.symlink_to(self.root / "missing-skill")
        result = self.install("--check")
        self.assertGreater(result.returncode, 0)
        self.assertIn("[pi] Skills directory exists:", result.stdout)
        self.assertIn("gear-example: Broken or missing link", result.stderr)
        self.assertIn(str(link), result.stderr)

    def test_pi_preserves_existing_agent_settings_and_resources(self):
        originals = {
            ".pi/agent/settings.json": '{"theme": "dark"}\n',
            ".claude/settings.json": '{"custom": true}\n',
            ".gemini/settings.json": '{"custom": true}\n',
            ".gemini/policies/custom.toml": "# User policy\n",
            ".config/opencode/plugins/custom.js": "// User plugin\n",
        }
        for relative, content in originals.items():
            path = self.home / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        self.successful_install("pi")
        for relative, content in originals.items():
            if relative == ".pi/agent/settings.json":
                settings = json.loads((self.home / relative).read_text())
                self.assertEqual(settings["theme"], "dark")
                self.assertEqual(settings["packages"], self.package_sources)
            else:
                self.assertEqual((self.home / relative).read_text(), content)
        self.assertEqual(list((self.home / ".pi").iterdir()), [self.home / ".pi/agent"])
        self.assertFalse((self.home / ".pi/agent/skills").exists())
        self.assertFalse((self.home / ".pi/.agents").exists())

    def test_claude_installation_preserves_legacy_shared_agent_links(self):
        links = self.legacy_links()
        self.prepare_claude()
        self.successful_install("claude")
        for link in links.values():
            self.assertTrue(link.is_symlink())

    @unittest.skipUnless(shutil.which("zsh"), "zsh is not installed")
    def test_pi_and_default_installation_also_work_with_zsh(self):
        self.shell = "zsh"
        self.successful_install("pi")
        self.assert_skills(".agents")
        self.assertTrue((self.home / ".pi/agent/settings.json").is_file())
        self.prepare_claude()
        self.successful_install()
        check = self.successful_install("--check")
        self.assertIn("[pi] Skills directory exists:", check)
        self.assertIn("All systems nominal!", check)

    def test_selected_legacy_directory_is_removed_only_when_empty(self):
        directory = self.home / ".gemini/skills"
        directory.mkdir(parents=True)
        (directory / "gear-example").symlink_to(self.repo / "skills/gear-example")
        self.successful_install("agy")
        self.assertFalse(directory.exists())
        self.assert_skills(".agents")

    def cube_installation(self):
        cube = self.root / "old Cube's checkout"
        cube.mkdir()
        (cube / "cube.sh").write_text("# Legacy fixture\n")
        rc = self.home / ".zshrc"
        rc.write_text(f"# Keep me\n\n# Cube AI Agent Alias\nsource {cube}/cube.sh\nexport KEEP=value\n")
        links = {}
        for base in (".claude", ".agents", ".gemini", ".config/opencode"):
            for name in self.skills:
                old = "cube-" + name[5:]
                links[f"{base}/skills/{old}"] = f"skills/{old}"
        links.update({
            ".claude/cube-status-line.sh": "agents/claude/cube-status-line.sh",
            ".config/opencode/plugins/cmux-notify.js": "agents/opencode/plugins/cmux-notify.js",
        })
        for dest, src in links.items():
            path = self.home / dest
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(cube / src)
        command = str(self.home / ".claude/cube-status-line.sh")
        (self.home / ".claude/settings.json").write_text(json.dumps({
            "statusLine": {"type": "command", "command": command}, "theme": "personal",
        }))
        return cube, links

    def test_explicit_migration_preview_activate_cleanup_and_reexecution(self):
        cube, links = self.cube_installation()
        rc = self.home / ".zshrc"
        claude = self.home / ".claude/settings.json"
        initial_rc, initial_claude = rc.read_bytes(), claude.read_bytes()
        plugin = self.home / ".config/opencode/plugins/cmux-notify.js"
        preview = self.successful_install("--preview", str(cube))
        self.assertIn("PLAN: Write", preview)
        self.assertIn("Legacy link retained until cleanup", preview)
        self.assertEqual(rc.read_bytes(), initial_rc)
        self.assertEqual(claude.read_bytes(), initial_claude)
        self.assertFalse((self.home / ".agents/skills/gear-example").exists())
        self.assertEqual(os.readlink(plugin), str(cube / links[str(plugin.relative_to(self.home))]))
        self.assertNotEqual(self.install("--cleanup", str(cube)).returncode, 0)

        output = self.successful_install("--activate", str(cube))
        self.assertIn("(was " + str(cube), output)
        self.assert_skills(".claude")
        self.assert_skills(".agents")
        self.assertEqual(rc.read_text(), f"# Keep me\n\n# Gear AI Agent Alias\n{self.gear_alias()}\nexport KEEP=value\n")
        self.assertEqual(json.loads(claude.read_text()), {
            "statusLine": {"type": "command", "command": str(self.home / ".claude/gear-status-line.sh")},
            "theme": "personal",
        })
        self.assertEqual([p.read_bytes() for p in self.home.glob(".zshrc.gear-backup-*")], [initial_rc])
        self.assertEqual([p.read_bytes() for p in claude.parent.glob(".settings.json.gear-backup-*")],
                         [initial_claude])
        for dest, src in links.items():
            self.assertEqual(os.readlink(self.home / dest), str((self.repo if self.home / dest == plugin else cube) / src))
        gear_link = self.home / ".agents/skills/gear-example"
        inodes = gear_link.lstat().st_ino, plugin.lstat().st_ino, rc.stat().st_ino, claude.stat().st_ino
        self.successful_install("--activate", str(cube))
        self.assertEqual(inodes, (gear_link.lstat().st_ino, plugin.lstat().st_ino, rc.stat().st_ino, claude.stat().st_ino))
        self.successful_install("--cleanup", str(cube))
        self.successful_install("--cleanup", str(cube))
        self.successful_install("--activate", str(cube))
        for dest in links:
            self.assertEqual((self.home / dest).is_symlink(), self.home / dest == plugin, dest)
        self.assertEqual(self.pi_calls(), [])
        self.assertTrue((cube / "cube.sh").exists())

    def test_manual_rollback_before_cleanup_restores_cube_shell_and_plugin(self):
        cube, links = self.cube_installation()
        (cube / "cube.sh").write_text("export GEAR_FIXTURE=loaded\n")
        rc = self.home / ".zshrc"
        rc.write_text(f"# Cube AI Agent Alias\nsource {shlex.quote(str(cube / 'cube.sh'))}\n")
        claude = self.home / ".claude/settings.json"
        initial_rc, initial_claude = rc.read_bytes(), claude.read_bytes()
        plugin_dest = ".config/opencode/plugins/cmux-notify.js"
        plugin = self.home / plugin_dest
        previous = Path(os.readlink(plugin))
        previous.parent.mkdir(parents=True)
        previous.write_text("// Previous plugin\n")
        output = self.successful_install("--activate", str(cube))
        self.assertEqual(os.readlink(plugin), str(self.repo / links[plugin_dest]))
        backups = [Path(line.partition("Backup: ")[2]) for line in output.splitlines() if "Backup: " in line]
        self.assertEqual(len(backups), 2)
        for original in (rc, claude):
            backup, = [path for path in backups if path.parent == original.parent]
            original.write_bytes(backup.read_bytes())
        old_plugin, = [line.partition(" (was ")[2][:-1] for line in output.splitlines()
                       if f"Link {plugin} → " in line]
        plugin.unlink()
        plugin.symlink_to(old_plugin)
        self.assertEqual(rc.read_bytes(), initial_rc)
        self.assertEqual(claude.read_bytes(), initial_claude)
        self.assertEqual(plugin.resolve(strict=True), previous)
        self.assert_alias_loads_in_bash_and_zsh(rc)
        if shutil.which("zsh"):
            env = dict(self.shell_env(), ZDOTDIR=str(self.home))
            env.pop("GEAR_FIXTURE", None)
            result = subprocess.run(["zsh", "-i", "-c", 'printf %s "$GEAR_FIXTURE"'], env=env,
                                    text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "loaded")
        self.assertTrue((self.home / ".agents/skills/cube-example").is_symlink())

    def test_migration_keeps_user_links_and_custom_settings(self):
        cube, _ = self.cube_installation()
        custom = self.home / ".agents/skills/cube-example"
        custom.unlink()
        custom.symlink_to(self.root / "custom-dead-target")
        # Gemini CLI policies are no longer managed, even when Cube created them.
        policy = self.home / ".gemini/policies/cube.toml"
        policy.parent.mkdir(parents=True)
        policy.symlink_to(cube / "agents/gemini/policies/cube.toml")
        claude = self.home / ".claude/settings.json"
        claude.write_text('{"statusLine": {"type": "command", "command": "custom-gear-status-line.sh"}}\n')
        gemini = self.home / ".gemini/settings.json"
        gemini.write_text('{"security": {"enablePermanentToolApproval": false}, "theme": "custom"}\n')
        before = claude.read_bytes(), gemini.read_bytes()
        preview = self.successful_install("--preview", str(cube))
        self.assertIn(f"Preserved unowned path: {custom}", preview)
        self.successful_install("--activate", str(cube))
        self.successful_install("--cleanup", str(cube))
        self.assertEqual(os.readlink(custom), str(self.root / "custom-dead-target"))
        self.assertEqual(os.readlink(policy), str(cube / "agents/gemini/policies/cube.toml"))
        self.assertEqual((claude.read_bytes(), gemini.read_bytes()), before)

    def test_cleanup_retains_owned_statusline_link_if_custom_command_may_use_it(self):
        cube, _ = self.cube_installation()
        settings = self.home / ".claude/settings.json"
        custom = {"statusLine": {"type": "command", "command": 'exec ~/.claude/cube-"status-line".sh'}}
        settings.write_text(json.dumps(custom))
        self.successful_install("--activate", str(cube))
        output = self.successful_install("--cleanup", str(cube))
        self.assertIn("custom statusLine may depend on it", output)
        self.assertTrue((self.home / ".claude/cube-status-line.sh").is_symlink())
        self.assertFalse((self.home / ".agents/skills/cube-example").is_symlink())
        self.assertEqual(json.loads(settings.read_text()), custom)

    def test_cleanup_does_not_block_on_custom_statusline_if_no_old_link_exists(self):
        cube, _ = self.cube_installation()
        (self.home / ".claude/cube-status-line.sh").unlink()
        settings = self.home / ".claude/settings.json"
        custom = {"statusLine": {"type": "command", "command": "/opt/cube-status-line.sh"}}
        settings.write_text(json.dumps(custom))
        self.successful_install("--activate", str(cube))
        output = self.successful_install("--cleanup", str(cube))
        self.assertNotIn("custom statusLine may depend on it", output)
        self.assertFalse((self.home / ".agents/skills/cube-example").is_symlink())
        self.assertEqual(json.loads(settings.read_text()), custom)

    def test_collision_on_new_destination_or_custom_plugin_aborts_before_mutations(self):
        cube, _ = self.cube_installation()
        rc = (self.home / ".zshrc").read_bytes()
        path = self.home / ".agents/skills/gear-example"
        path.mkdir()
        result = self.install("--activate", str(cube))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"preserved existing path {path}", result.stderr)
        self.assertEqual(list(path.iterdir()), [])
        self.assertFalse((self.home / ".claude/skills/gear-example").is_symlink())
        path.rmdir()
        plugin = self.home / ".config/opencode/plugins/cmux-notify.js"
        plugin.unlink()
        plugin.symlink_to(self.root / "custom-plugin")
        result = self.install("--activate", str(cube))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"preserved existing path {plugin}", result.stderr)
        self.assertEqual(os.readlink(plugin), str(self.root / "custom-plugin"))
        self.assertEqual((self.home / ".zshrc").read_bytes(), rc)
        self.assertEqual(self.pi_calls(), [])

    def test_migration_does_not_modify_custom_shell_registration(self):
        cube, _ = self.cube_installation()
        rc = self.home / ".zshrc"
        rc.write_text(f'[[ -f "{cube}/cube.sh" ]] && source "{cube}/cube.sh"\n')
        before = rc.read_bytes()
        result = self.install("--activate", str(cube))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("preserved unrecognized Cube shell registration", result.stderr)
        self.assertEqual(rc.read_bytes(), before)
        self.assertFalse((self.home / ".claude/gear-status-line.sh").is_symlink())

    def test_fresh_install_preserves_conflicting_symlinks_and_symlinked_parent(self):
        shared = self.home / ".agents"
        external = self.root / "custom"
        external.mkdir()
        shared.symlink_to(external, target_is_directory=True)
        failed = self.install("pi")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Preserved custom parent", failed.stderr)
        self.assertEqual(list(external.iterdir()), [])
        self.assertFalse((self.home / ".zshrc").exists())
        self.assertEqual(self.pi_calls(), [])
        shared.unlink()
        link = shared / "skills/gear-example"
        link.parent.mkdir(parents=True)
        link.symlink_to(external / "missing")
        failed = self.install("pi")
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(os.readlink(link), str(external / "missing"))
        self.assertFalse((self.home / ".zshrc").exists())

    def test_migration_can_select_one_agent_without_touching_other_resources(self):
        cube, links = self.cube_installation()
        result = self.install("pi")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("use --preview", result.stderr)
        self.assertEqual(self.pi_calls(), [])
        self.successful_install("--activate", str(cube), "pi")
        self.assert_skills(".agents")
        self.assertFalse((self.home / ".claude/gear-status-line.sh").is_symlink())
        self.assertFalse((self.home / ".gemini/policies/gear.toml").is_symlink())
        self.successful_install("--cleanup", str(cube), "pi")
        for dest, src in links.items():
            if dest.startswith(".agents/"):
                self.assertFalse((self.home / dest).is_symlink())
            else:
                self.assertEqual(os.readlink(self.home / dest), str(cube / src))
        self.assertEqual(self.pi_calls(), [])

    def assert_alias_loads_in_bash_and_zsh(self, rc):
        for shell in ("bash", "zsh"):
            if shutil.which(shell):
                with self.subTest(shell=shell):
                    result = subprocess.run([shell, "-c", 'source "$1" && printf %s "$GEAR_FIXTURE"',
                                             shell, str(rc)], env=self.shell_env(), text=True,
                                            capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, "loaded")

    def test_alias_quotes_checkout_paths_for_bash_and_zsh(self):
        new_repo = self.root / "habi's Gear checkout"
        self.repo.rename(new_repo)
        self.repo = new_repo
        (self.repo / "gear.sh").write_text("export GEAR_FIXTURE=loaded\n")
        startup = self.root / "startup"
        startup.mkdir()
        sentinel = self.root / "inherited-startup-ran"
        script = startup / ".zshenv"
        script.write_text(f'touch "{sentinel}"\n')
        self.env.update(BASH_ENV=str(script), ENV=str(script), ZDOTDIR=str(startup))
        self.successful_install("opencode")
        self.assert_alias_loads_in_bash_and_zsh(self.home / ".zshrc")
        self.assertFalse(sentinel.exists())

    def test_migration_handles_mixed_line_endings_without_broken_source(self):
        cube, _ = self.cube_installation()
        rc = self.home / ".zshrc"
        before = rc.read_bytes().replace(b"# Cube AI Agent Alias\n", b"# Cube AI Agent Alias\r\n")
        rc.write_bytes(before)
        (self.repo / "gear.sh").write_text("export GEAR_FIXTURE=loaded\n")
        self.successful_install("--activate", str(cube))
        self.assert_alias_loads_in_bash_and_zsh(rc)
        self.assertIn(f"{self.gear_alias()}\n".encode(), rc.read_bytes())

    def test_alias_probe_rejects_registrations_inside_heredoc_or_compound(self):
        cube, _ = self.cube_installation()
        rc = self.home / ".zshrc"
        for opening, closing in (("cat <<'EXAMPLE'\n", "EXAMPLE\n"), ("if false; then\n", "fi\n"),
                                 ("false &&\n", ""), ("true ||\n", ""), ("cat |\n", ""),
                                 ("alias gear_gate='false &&'\ngear_gate\n", "")):
            with self.subTest(opening=opening):
                content = f"{opening}# Cube AI Agent Alias\nsource {cube}/cube.sh\n{closing}"
                rc.write_text(content)
                result = self.install("--activate", str(cube))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Cannot verify top-level shell registration", result.stderr)
                self.assertEqual(rc.read_text(), content)
                self.assertFalse((self.home / ".claude/gear-status-line.sh").is_symlink())
        rc.write_text(f"# Cube AI Agent Alias\nsource {cube}/cube.sh\n")
        self.successful_install("--activate", str(cube))
        for content in (f"cat <<'EXAMPLE'\n# Gear AI Agent Alias\n{self.gear_alias()}\nEXAMPLE\n",
                        f"false &&\n# Gear AI Agent Alias\n{self.gear_alias()}\n",
                        f"alias gear_gate='false &&'\ngear_gate\n# Gear AI Agent Alias\n{self.gear_alias()}\n"):
            rc.write_text(content)
            for args in (("--check",), ("--cleanup", str(cube))):
                result = self.install(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Cannot verify top-level shell registration", result.stderr)
            self.assertTrue((self.home / ".agents/skills/cube-example").is_symlink())

    def test_fresh_registration_is_inserted_before_user_commands(self):
        rc = self.home / ".zshrc"
        header = b"# Header\n\n"
        user_code = b"alias source='false'\nreturn 0\n"
        rc.write_bytes(header + user_code)
        (self.repo / "gear.sh").write_text("export GEAR_FIXTURE=loaded\n")
        self.successful_install("opencode")
        self.assertEqual(rc.read_bytes(), header + f"# Gear AI Agent Alias\n{self.gear_alias()}\n".encode() + user_code)
        self.assert_alias_loads_in_bash_and_zsh(rc)

    def test_crlf_blank_line_before_registration_is_not_shell_whitespace(self):
        cube, _ = self.cube_installation()
        rc = self.home / ".zshrc"
        clean = rc.read_bytes()
        rc.write_bytes(b" \r\n" + clean)
        result = self.install("--activate", str(cube))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cannot verify top-level shell registration", result.stderr)
        self.assertEqual(rc.read_bytes(), b" \r\n" + clean)
        rc.write_bytes(clean)
        self.successful_install("--activate", str(cube))
        active = rc.read_bytes()
        rc.write_bytes(b"\r\n" + active)
        for args in (("--check",), ("--cleanup", str(cube))):
            result = self.install(*args)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Cannot verify top-level shell registration", result.stderr)
        self.assertTrue((self.home / ".agents/skills/cube-example").is_symlink())

    def test_cleanup_requires_exact_lf_lines_in_gear_block(self):
        cube, _ = self.cube_installation()
        rc = self.home / ".zshrc"
        self.successful_install("--activate", str(cube))
        variants = (rc.read_bytes().replace(b"# Gear AI Agent Alias\n", b"# Gear AI Agent Alias\r\n"),
                    f"# Gear AI Agent Alias\n{self.gear_alias()}".encode())
        for original in variants:
            with self.subTest(original=original):
                rc.write_bytes(original)
                for args in (("--check",), ("--cleanup", str(cube))):
                    result = self.install(*args)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("cannot match the Gear marker", result.stderr)
                self.assertEqual(rc.read_bytes(), original)
                self.assertTrue((self.home / ".agents/skills/cube-example").is_symlink())

    def test_source_path_identifies_the_loaded_gear_checkout(self):
        shutil.copyfile(INSTALLER.parent.parent / "gear.sh", self.repo / "gear.sh")
        self.successful_install("opencode")
        for shell in ("bash", "zsh"):
            if shutil.which(shell):
                with self.subTest(shell=shell):
                    result = subprocess.run([shell, "-c", 'unset GEAR_ALIASES_FROM; source "$1" &&'
                                             ' printf %s "$GEAR_ALIASES_FROM"',
                                             shell, str(self.home / ".zshrc")], env=self.shell_env(),
                                            text=True, capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, str(self.repo / "gear.sh"))

    def test_unrecognized_gear_block_is_preserved_without_adding_another_registration(self):
        alternate = self.root / "older-gear"
        alternate.mkdir()
        (alternate / "gear.sh").write_text("# Older Gear\n")
        rc = self.home / ".zshrc"
        exact_marker = "# Gear AI Agent Alias"
        other_source = self.gear_alias().replace(str(self.repo), str(alternate))
        cases = [(exact_marker, other_source), (exact_marker, f"{self.gear_alias()} # user annotation")]
        for marker in (f"  {exact_marker}", f"{exact_marker} \t", "#  Gear\tAI  Agent Alias", "#Gear AI Agent Alias"):
            cases.extend(((marker, self.gear_alias()), (marker, other_source)))
        for marker, command in cases:
            with self.subTest(marker=marker, command=command):
                original = f"{marker}\n{command}\n"
                rc.write_text(original)
                result = self.install("opencode")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("cannot match the Gear marker", result.stderr)
                self.assertEqual(rc.read_text(), original)
                self.assertFalse((self.home / ".agents/skills/gear-example").is_symlink())

    def test_shell_registration_does_not_treat_standalone_cr_as_a_new_line(self):
        cube, _ = self.cube_installation()
        rc = self.home / ".zshrc"
        original = f"# User comment\r# Cube AI Agent Alias\rsource {cube}/cube.sh\n".encode()
        rc.write_bytes(original)
        result = self.install("--activate", str(cube))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("standalone CR", result.stderr)
        self.assertEqual(rc.read_bytes(), original)
        self.assertFalse((self.home / ".agents/skills/gear-example").is_symlink())

    @unittest.skipUnless(sys.platform == "darwin", "macOS inheritable ACL syntax")
    def test_migration_does_not_stage_user_contents_under_inherited_access(self):
        cube, _ = self.cube_installation()
        rc = self.home / ".zshrc"
        original = rc.read_bytes()
        subprocess.run(["/bin/chmod", "+a", "everyone allow read,search,file_inherit,directory_inherit",
                        str(self.home)], check=True)
        result = self.install("--activate", str(cube))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cannot verify private staging or backup permissions", result.stderr)
        self.assertEqual(rc.read_bytes(), original)
        self.assertEqual(list(self.home.glob(".zshrc.gear-backup-*")), [])
        self.assertEqual(list(self.home.glob(".gear-write-*")), [])
        self.assertFalse((self.home / ".agents/skills/gear-example").is_symlink())

    @unittest.skipUnless(sys.platform == "darwin" or shutil.which("setfacl"), "ACL tooling not installed")
    def test_migration_preserves_acl_and_mode_on_replaced_files(self):
        cube, _ = self.cube_installation()
        rc = self.home / ".zshrc"
        claude = self.home / ".claude/settings.json"
        metadata = []
        for path in (rc, claude):
            path.chmod(0o640)
            if sys.platform == "darwin":
                subprocess.run(["/bin/chmod", "+a", "everyone deny execute", str(path)], check=True)
                command = ["/bin/ls", "-bden", str(path)]
                read_acl = lambda cmd: subprocess.check_output(cmd).splitlines()[1:]
            else:
                uid = 65534 if os.getuid() != 65534 else 65533
                subprocess.run(["setfacl", "-m", f"u:{uid}:r--", str(path)], check=True)
                command = ["getfacl", "-cpn", str(path)]
                read_acl = subprocess.check_output
            access = read_acl(command)
            self.assertTrue(access)
            metadata.append((path, command, access, path.stat().st_mode))
        self.successful_install("--activate", str(cube))
        for path, command, access, mode in metadata:
            self.assertEqual(path.stat().st_mode, mode)
            self.assertEqual(read_acl(command), access)

    def test_migration_checks_backup_permissions_before_writing_contents(self):
        cube, _ = self.cube_installation()
        rc = self.home / ".zshrc"
        original = rc.read_bytes()
        # Simulate inherited access on the backup only, with normal staging permissions.
        script = '''
import pathlib
import runpy
import sys
from unittest.mock import patch

module = runpy.run_path('scripts/gear_setup.py')
assert_private = module['assert_private']
file_access = module['file_access']
checked = []

def access(path):
    if '.gear-backup-' in path.name:
        assert path.read_bytes() == b''
        checked.append(path)
        return (0o644, path.stat().st_uid, path.stat().st_gid), {}
    return file_access(path)

sys.argv = ['gear_setup.py', '--activate', sys.argv[1]]
with patch.dict(assert_private.__globals__, {'file_access': access}):
    result = module['main']()
assert checked and not checked[0].exists()
sys.exit(result)
'''
        result = subprocess.run([sys.executable, "-c", script, str(cube)], cwd=self.repo,
                                env=self.shell_env(), capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("Cannot verify private staging or backup permissions", result.stderr)
        self.assertEqual(rc.read_bytes(), original)
        self.assertFalse((self.home / ".agents/skills/gear-example").is_symlink())

    def test_unsupported_python_fails_before_migration_touches_home(self):
        cube, _ = self.cube_installation()
        python = self.bin / "python3"
        python.write_text("#!/bin/sh\nexit 1\n")
        python.chmod(0o755)
        before = (self.home / ".zshrc").read_bytes()
        result = self.install("--activate", str(cube))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("3.8 or newer", result.stdout)
        self.assertEqual((self.home / ".zshrc").read_bytes(), before)
        self.assertFalse((self.home / ".agents/skills/gear-example").is_symlink())

    def test_runtime_check_never_moves_or_merges_project_data(self):
        project = self.root / "other project"
        legacy = project / ".cube"
        legacy.mkdir(parents=True)
        (legacy / "review.md").write_bytes(b"legacy review\n")
        output = self.successful_install("--runtime-check", str(project))
        self.assertIn("Manual migration candidate", output)
        gear = project / ".gear"
        self.assertFalse(gear.exists())
        gear.mkdir()
        (gear / "review.md").write_bytes(b"gear review\n")
        result = self.install("--runtime-check", str(project))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Nothing moved or merged", result.stderr)
        self.assertEqual((legacy / "review.md").read_bytes(), b"legacy review\n")
        self.assertEqual((gear / "review.md").read_bytes(), b"gear review\n")

    def pi_calls(self):
        if not self.pi_log.exists():
            return []
        return [json.loads(line) for line in self.pi_log.read_text().splitlines()]

    def pi_settings(self, value):
        path = self.home / ".pi/agent/settings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))
        return path

    def test_pi_installs_then_updates_only_managed_packages(self):
        self.pi_settings({"packages": ["npm:user-package"], "theme": "custom"})
        self.successful_install("pi")
        self.successful_install("pi")
        calls = self.pi_calls()
        self.assertEqual([call["args"] for call in calls],
                         [["install", source] for source in self.package_sources] +
                         [["update", source] for source in self.package_sources])
        for call in calls:
            self.assertNotEqual(Path(call["cwd"]), self.repo)
            self.assertFalse(Path(call["cwd"]).exists())
        settings = json.loads((self.home / ".pi/agent/settings.json").read_text())
        self.assertEqual(settings["theme"], "custom")
        self.assertIn("npm:user-package", settings["packages"])

    def test_other_agent_selection_does_not_call_pi(self):
        self.successful_install("opencode")
        self.assertEqual(self.pi_calls(), [])
        self.assertFalse((self.home / ".pi").exists())

    def test_check_is_read_only_and_does_not_invoke_pi(self):
        self.prepare_claude()
        self.successful_install()
        before = {str(p): p.read_bytes() for p in self.home.rglob("*")
                  if p.is_file() and not p.is_symlink()}
        calls = self.pi_calls()
        output = self.successful_install("--check")
        self.assertIn("installed 2.0.0 (local files only)", output)
        self.assertIn("extension loading are not checked", output)
        self.assertEqual(self.pi_calls(), calls)
        self.assertEqual(before, {str(p): p.read_bytes() for p in self.home.rglob("*")
                                 if p.is_file() and not p.is_symlink()})

    def test_pi_repairs_missing_managed_installation_and_keeps_filters(self):
        source = self.package_sources[0]
        entry = {"source": source, "extensions": [], "skills": ["custom"]}
        path = self.pi_settings({"packages": [entry]})
        self.successful_install("pi")
        self.assertEqual(self.pi_calls()[0]["args"], ["install", source])
        self.assertEqual(json.loads(path.read_text())["packages"][0], entry)
        self.successful_install("pi")
        self.assertEqual(json.loads(path.read_text())["packages"][0], entry)

    def test_pi_preserves_and_reports_version_constraints_and_duplicates(self):
        source = self.package_sources[0]
        for entries in ([source + "@1.0.0"], [source, source],
                        [{"source": source + "@latest", "extensions": []}]):
            with self.subTest(entries=entries):
                path = self.pi_settings({"packages": entries})
                result = self.install("pi")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("preserved, skipped", result.stdout)
                self.assertEqual(json.loads(path.read_text())["packages"][:len(entries)], entries)
                self.assertFalse(any(call["args"][1] == source for call in self.pi_calls()))
                self.assertNotIn("Setup complete!", result.stdout)

    def test_invalid_settings_stop_before_any_installation(self):
        for value in ([], {"packages": {}}, {"packages": [None]}, {"packages": [{"source": 1}]}):
            with self.subTest(value=value):
                path = self.pi_settings(value)
                before = path.read_bytes()
                result = self.install("pi")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(self.pi_calls(), [])
                self.assertFalse((self.home / ".zshrc").exists())
        path.write_text("{invalid json")
        self.assertNotEqual(self.install("pi").returncode, 0)
        self.assertEqual(path.read_text(), "{invalid json")

    def test_pi_agent_directory_file_stops_before_any_installation(self):
        path = self.root / "not-a-directory"
        path.write_text("preserve this file\n")
        self.env["PI_CODING_AGENT_DIR"] = str(path)

        result = self.install("pi")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Package preflight failed", result.stdout)
        self.assertIn(str(path), result.stdout)
        self.assertEqual(path.read_text(), "preserve this file\n")
        self.assertEqual(self.pi_calls(), [])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_invalid_manifest_stops_before_any_installation(self):
        path = self.repo / "agents/pi/packages.txt"
        for content in ("", "npm:pi-tools@latest\n", "$(touch injected)\n",
                        "npm:pi-tools\nnpm:pi-tools\n", "npm:../escape\n"):
            with self.subTest(content=content):
                path.write_text(content)
                self.assertNotEqual(self.install("pi").returncode, 0)
                self.assertEqual(self.pi_calls(), [])
                self.assertFalse((self.home / ".zshrc").exists())

    def test_package_failure_reports_partial_success_and_retry_recovers(self):
        source = self.package_sources[0]
        self.env["FAKE_PI_FAIL"] = source
        result = self.install("pi")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exit 2", result.stdout)
        self.assertIn("Setup incomplete", result.stdout)
        self.assertEqual(len(self.pi_calls()), len(self.package_sources))
        self.env.pop("FAKE_PI_FAIL")
        self.successful_install("pi")

    def test_success_exit_without_installed_files_is_not_success(self):
        self.env["FAKE_PI_NOOP"] = "1"
        result = self.install("pi")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("installation verification failed", result.stdout)
        self.assertNotIn("Setup complete!", result.stdout)

    def test_corrupt_package_metadata_is_reported_and_repaired(self):
        self.successful_install("pi")
        source = self.package_sources[0]
        path = self.home / ".pi/agent/npm/node_modules" / source[4:] / "package.json"
        for content in ("{invalid", "[]", '{"name": "wrong", "version": "1.0.0"}'):
            with self.subTest(content=content):
                path.write_text(content)
                result = self.install("--check")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("managed installation missing or invalid", result.stdout)
                self.successful_install("pi")
                self.assertIn(["install", source], [call["args"] for call in self.pi_calls()[-2:]])

    def test_offline_install_fails_without_modification(self):
        self.env["PI_OFFLINE"] = "true"
        result = self.install("pi")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PI_OFFLINE", result.stdout)
        self.assertEqual(self.pi_calls(), [])
        self.assertFalse((self.home / ".zshrc").exists())

    def test_pi_missing_cli_is_not_auto_installed(self):
        (self.bin / "pi").unlink()
        for name in ("bash", "basename", "python3"):
            (self.bin / name).symlink_to(shutil.which(name))
        self.env["PATH"] = str(self.bin)
        result = self.install("pi")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CLI not found", result.stdout)
        self.assertFalse((self.home / ".zshrc").exists())
        self.assertEqual(self.pi_calls(), [])

    def test_missing_python_is_reported_before_modification(self):
        # A minimal PATH prevents fallback to the real host's Python or Pi.
        for name in ("bash", "basename"):
            (self.bin / name).symlink_to(shutil.which(name))
        self.env["PATH"] = str(self.bin)
        result = self.install("pi")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("python3 is required", result.stdout)
        self.assertFalse((self.home / ".zshrc").exists())
        self.assertEqual(self.pi_calls(), [])

    def test_pi_honors_agent_directory_override_without_touching_default(self):
        self.env["PI_CODING_AGENT_DIR"] = "custom-pi"
        self.successful_install("pi")
        self.assertTrue((self.repo / "custom-pi/settings.json").is_file())
        self.assertFalse((self.home / ".pi").exists())
        # Resolve the relative override from the repository, not the neutral cwd.
        result = self.install("--check")
        self.assertIn("installed 2.0.0", result.stdout)

    def test_check_reports_missing_registration_and_installation(self):
        self.pi_settings({"packages": [self.package_sources[0]]})
        result = self.install("--check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("managed installation missing or invalid", result.stdout)
        self.assertIn("not registered in personal settings", result.stdout)
        self.assertEqual(self.pi_calls(), [])

    def test_scoped_npm_packages_are_supported(self):
        source = "npm:@example/tools"
        (self.repo / "agents/pi/packages.txt").write_text(source + "\n")
        self.successful_install("pi")
        self.assertEqual(self.pi_calls()[0]["args"], ["install", source])
        self.assertTrue((self.home / ".pi/agent/npm/node_modules/@example/tools/package.json").is_file())


if __name__ == "__main__":
    unittest.main()
