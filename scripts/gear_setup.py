"""Plan and apply local Gear resources without touching packages or project data."""

import argparse
from dataclasses import dataclass
import errno
import json
import os
from pathlib import Path
import shlex
import stat
import subprocess
import sys
import tempfile


AGENTS = ("claude", "gemini", "opencode", "pi")
GEAR = Path(__file__).resolve().parents[1]
ALIAS_COMMENT = "# Gear AI Agent Alias"
CUBE_ALIAS_COMMENT = "# Cube AI Agent Alias"


def present(path):
    return path.is_symlink() or path.exists()


def points_to(path, target):
    return path.is_symlink() and os.readlink(path) == str(target)


def resource_parent(home, path):
    for parent in reversed(path.relative_to(home).parents):
        if parent == Path("."):
            continue
        candidate = home / parent
        if candidate.is_symlink() or (candidate.exists() and not candidate.is_dir()):
            raise ValueError(f"Preserved custom parent: {candidate}")


def regular_bytes(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError(f"Preserved non-regular, linked, or custom file: {path}")
    return path.read_bytes()


def source_line(path):
    return f"source {shlex.quote(str(path))}"


def first_shell_command(lines):
    # Never interpret or execute user shell code. Only a leading comment block
    # can precede a verified registration without influencing shell parsing.
    for i, line in enumerate(lines):
        text = line.lstrip(" \t")
        if text and not text.startswith("#"):
            return i
    return len(lines)


def file_access(path):
    info = path.stat()
    mode_owner = (stat.S_IMODE(info.st_mode), info.st_uid, info.st_gid)
    if sys.platform == "darwin":
        # -e displays ACL entries, -n uses numeric IDs, -b escapes the filename.
        listing = subprocess.check_output(["/bin/ls", "-bden", str(path)])
        return mode_owner, listing.splitlines()[1:]
    return mode_owner, {name: os.getxattr(path, name) for name in os.listxattr(path)
                        if name.startswith(("system.", "security."))}


def assert_private(path):
    (mode, owner, _), access = file_access(path)
    acl = access if sys.platform == "darwin" else any("acl" in name for name in access)
    if owner != os.geteuid() or mode & 0o077 or acl:
        raise ValueError(f"Cannot verify private staging or backup permissions: {path}")


def rc_path(home):
    shell = Path(os.environ.get("SHELL", "")).name
    if shell == "zsh":
        return home / ".zshrc"
    if shell == "bash" and sys.platform == "darwin":
        return home / ".bash_profile"
    return home / ".bashrc"


def json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def settings_json(path, before):
    try:
        settings = json.loads(before, object_pairs_hook=json_object)
        if not isinstance(settings, dict):
            raise ValueError("expected a JSON object")
        return settings
    except (ValueError, UnicodeError) as exc:
        raise ValueError(f"Preserved invalid settings: {path}: {exc}") from exc


def json_bytes(value):
    return (json.dumps(value, indent=2) + "\n").encode()


@dataclass
class Change:
    path: Path
    before: object
    after: object
    backup: bool = False
    label: str = ""
    prune: bool = False

    def description(self):
        if self.after is None:
            return f"Remove managed link: {self.path} → {self.before}"
        if isinstance(self.after, Path):
            previous = f" (was {self.before})" if self.before is not None else ""
            return f"Link {self.path} → {self.after}{previous}"
        return f"Write {self.path} ({self.label})"

    def verify_before(self, home):
        resource_parent(home, self.path)
        if isinstance(self.before, Path):
            if not points_to(self.path, self.before):
                raise ValueError(f"Link changed since inspection: {self.path}")
        elif self.before is None:
            if present(self.path):
                raise ValueError(f"Path appeared since inspection: {self.path}")
        elif regular_bytes(self.path) != self.before:
            raise ValueError(f"File changed since inspection: {self.path}")

    def apply(self, home):
        self.verify_before(home)
        if self.after is None:
            self.path.unlink()
            if self.prune:
                try:
                    self.path.parent.rmdir()
                except OSError as exc:
                    if exc.errno not in (errno.ENOTEMPTY, errno.EEXIST):
                        raise
        elif isinstance(self.after, Path):
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.before is None:
                self.path.symlink_to(self.after)
            else:
                with tempfile.TemporaryDirectory(prefix=".gear-link-", dir=self.path.parent) as directory:
                    staged = Path(directory) / "link"
                    staged.symlink_to(self.after)
                    self.verify_before(home)
                    staged.replace(self.path)
        else:
            self.write_file(home)
        print(f"✅ {self.description()}")

    def write_file(self, home):
        if self.before is None:
            with self.path.open("xb") as output:
                output.write(self.after)
            return
        # Keep the staged file private even when its copied ACL permits other users.
        with tempfile.TemporaryDirectory(prefix=".gear-write-", dir=self.path.parent) as directory:
            assert_private(Path(directory))
            staged = Path(directory) / "settings"
            access = file_access(self.path)
            flags = ["-p"] if sys.platform == "darwin" else ["--preserve=mode,ownership,xattr"]
            copy = subprocess.run(["/bin/cp", *flags, str(self.path), str(staged)], capture_output=True)
            if copy.returncode:
                raise ValueError(f"Cannot copy file metadata; preserved {self.path}")
            staged.write_bytes(self.after)
            if file_access(staged) != access:
                raise ValueError(f"Cannot preserve file permissions or ACL; preserved {self.path}")
            if self.backup:
                self.backup_file()
            self.verify_before(home)
            if file_access(self.path) != access:
                raise ValueError(f"File permissions changed since inspection: {self.path}")
            staged.replace(self.path)

    def backup_file(self):
        fd, name = tempfile.mkstemp(prefix=f".{self.path.name.lstrip('.')}.gear-backup-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "wb") as backup:
                assert_private(Path(name))
                backup.write(self.before)
        except (OSError, ValueError, subprocess.CalledProcessError):
            Path(name).unlink()
            raise
        print(f"   Backup: {name}")


class Setup:
    def __init__(self, home, agents, legacy=None):
        self.home = home
        self.agents = agents
        self.legacy = legacy
        self.skills = sorted(directory.name for directory in (GEAR / "skills").glob("gear-*")
                             if (directory / "SKILL.md").is_file())
        if not self.skills:
            raise ValueError("No Gear skills found")
        self.changes = []
        self.errors = []
        self.messages = []

    def inspect(self, operation, *args):
        try:
            operation(*args)
        except (OSError, ValueError) as exc:
            self.errors.append(str(exc))

    def assets(self):
        for base, label in ((".claude", "claude"), (".agents", "gemini opencode pi")):
            selected = [agent for agent in self.agents if agent in label.split()]
            if selected:
                for name in self.skills:
                    yield "] [".join(selected), f"{base}/skills/{name}", f"skills/{name}", None
        if "claude" in self.agents:
            yield "Claude", ".claude/gear-status-line.sh", "agents/claude/gear-status-line.sh", None
        if "gemini" in self.agents:
            yield "Gemini", ".gemini/policies/gear.toml", "agents/gemini/policies/gear.toml", None
        if "opencode" in self.agents:
            plugin = "agents/opencode/plugins/cmux-notify.js"
            yield "OpenCode", ".config/opencode/plugins/cmux-notify.js", plugin, plugin

    def legacy_assets(self):
        for _, dest, src, same_dest in self.assets():
            if same_dest is None:
                yield (dest.replace("gear-", "cube-").replace("gear.toml", "cube.toml"),
                       src.replace("gear-", "cube-").replace("gear.toml", "cube.toml"))
        yield from self.deprecated_skills("cube")

    def deprecated_skills(self, prefix):
        for agent, base in (("gemini", ".gemini"), ("opencode", ".config/opencode")):
            if agent in self.agents:
                for gear_name in self.skills:
                    name = f"{prefix}-{gear_name[5:]}"
                    yield f"{base}/skills/{name}", f"skills/{name}"

    def install_link(self, label, dest, src, legacy_src):
        path = self.home / dest
        target = GEAR / src
        resource_parent(self.home, path)
        if not target.exists():
            raise ValueError(f"Missing Gear source: {target}")
        if points_to(path, target):
            self.messages.append(f"✅ [{label}] {path.name} is already symlinked.")
            return
        previous = self.legacy / legacy_src if self.legacy and legacy_src else None
        if present(path) and not (previous and points_to(path, previous)):
            raise ValueError(f"Conflict: preserved existing path {path}")
        self.messages.append(f"🔧 [{label}] {path.name}")
        self.changes.append(Change(path, previous if present(path) else None, target))

    def remove_link(self, dest, root, src, prune=False):
        path = self.home / dest
        resource_parent(self.home, path)
        if not present(path):
            return
        target = root / src
        if not points_to(path, target):
            self.messages.append(f"⚠️  Preserved unowned path: {path}")
            return
        self.changes.append(Change(path, target, None, prune=prune))

    def shell_alias(self, check=False):
        path = rc_path(self.home)
        before = regular_bytes(path) if present(path) else None
        # Shell input has physical LF-delimited lines, not Python's Unicode line separators.
        chunks = (before or b"").decode("utf-8", errors="surrogateescape").split("\n")
        rows = [line + "\n" for line in chunks[:-1]] + [chunks[-1]]
        lines = [row[:-2] if row.endswith("\r\n") else row.rstrip("\n") for row in rows]
        if any("\r" in line or "\0" in line for line in lines):
            raise ValueError(f"Cannot verify shell registration with a standalone CR or NUL in {path}")
        shell_path = GEAR / "gear.sh"
        if any(char in str(shell_path) for char in "\r\n"):
            raise ValueError("Cannot register a checkout path containing a newline")
        # Quoted command words prevent shell aliases from changing the registration.
        desired = r"\builtin \source " + shlex.quote(str(shell_path))
        first = first_shell_command([row.rstrip("\n") for row in rows])
        registrations = [i for i, line in enumerate(lines) if line == desired]
        marker_words = ALIAS_COMMENT[1:].split()
        markers = [i for i, line in enumerate(lines) if line.lstrip().startswith("#")
                   and line.lstrip()[1:].split() == marker_words]
        if markers and (len(markers) != 1 or registrations != [markers[0] + 1]
                        or rows[markers[0]] != ALIAS_COMMENT + "\n"
                        or rows[registrations[0]] != desired + "\n"):
            raise ValueError(f"Conflict: cannot match the Gear marker to a managed shell registration in {path}")
        if registrations:
            i = registrations[0]
            if len(registrations) != 1 or rows[i].endswith("\r\n") or i != first:
                raise ValueError(f"Cannot verify top-level shell registration in {path}; inspect it manually")
        if check:
            if not registrations:
                raise ValueError(f"[Alias] gear.sh is NOT sourced in {path}")
            self.messages.append(f"✅ [Alias] gear.sh registration found in {path} (not executed)")
            return
        if self.legacy:
            legacy_script = self.legacy / "cube.sh"
            old_lines = {f"source {legacy_script}", source_line(legacy_script)}
            candidates = [i for i, line in enumerate(lines) if line in old_lines]
            suspicious = [i for i, line in enumerate(lines) if "cube.sh" in line
                          and not line.lstrip().startswith("#") and i not in candidates]
            if (suspicious or len(candidates) > 1
                    or any(not i or lines[i - 1] != CUBE_ALIAS_COMMENT for i in candidates)):
                raise ValueError(f"Conflict: preserved unrecognized Cube shell registration in {path}")
            if candidates:
                i = candidates[0]
                if i != first:
                    raise ValueError(f"Cannot verify top-level shell registration in {path}; inspect it manually")
                rows[i - 1:i + 1] = [ALIAS_COMMENT + "\n", desired + "\n"]
                self.changes.append(Change(path, before, "".join(rows).encode("utf-8", "surrogateescape"),
                                           backup=True, label="replace Cube shell registration"))
                return
        elif CUBE_ALIAS_COMMENT in lines:
            raise ValueError(f"Existing Cube shell registration in {path}; use --preview with the Cube checkout")
        if not registrations:
            aliases = {f"source {shell_path}", source_line(shell_path), f". {shlex.quote(str(shell_path))}"}
            if any(line.strip() in aliases for line in lines):
                raise ValueError(f"Conflict: preserved unrecognized Gear shell registration in {path}")
            prefix = "".join(rows[:first]).encode("utf-8", "surrogateescape")
            tail = (before or b"")[len(prefix):]
            separator = b"\n" if prefix and not prefix.endswith(b"\n") else b""
            after = prefix + separator + f"{ALIAS_COMMENT}\n{desired}\n".encode() + tail
            self.changes.append(Change(path, before, after, backup=self.legacy is not None and before is not None,
                                       label="register Gear shell aliases"))

    def claude_settings(self, check=False, offer=False):
        path = self.home / ".claude/settings.json"
        resource_parent(self.home, path)
        if not present(path):
            self.messages.append(f"⚠️  [Claude] settings.json not found: {path}")
            return
        before = regular_bytes(path)
        settings = settings_json(path, before)
        command = self.home / ".claude/gear-status-line.sh"
        desired = {"type": "command", "command": shlex.quote(str(command))}
        legacy_link = self.home / ".claude/cube-status-line.sh"
        old = {"type": "command", "command": str(legacy_link)}
        current = settings.get("statusLine")
        if current == desired:
            self.messages.append("✅ [Claude] settings.json statusLine: Configured")
            return
        if check:
            self.messages.append("ℹ️  [Claude] statusLine not managed by Gear")
            return
        if "statusLine" in settings:
            if not (self.legacy and current == old
                    and points_to(legacy_link, self.legacy / "agents/claude/cube-status-line.sh")):
                self.messages.append(f"⚠️  [Claude] Preserved custom or unverified statusLine in {path}")
                return
        elif offer and sys.stdin.isatty() and input("Add the Gear statusLine? (y/N): ").lower() != "y":
            return
        settings["statusLine"] = desired
        self.changes.append(Change(path, before, json_bytes(settings), backup=self.legacy is not None,
                                   label="configure Gear statusLine"))

    def cleanup_legacy_statusline(self, dest, src):
        link = self.home / dest
        resource_parent(self.home, link)
        if not points_to(link, self.legacy / src):
            self.remove_link(dest, self.legacy, src)
            return
        path = self.home / ".claude/settings.json"
        if present(path):
            try:
                settings = settings_json(path, regular_bytes(path))
            except (OSError, ValueError) as exc:
                self.messages.append(f"⚠️  Preserved {link}; cannot verify settings: {exc}")
                return
            command = self.home / ".claude/gear-status-line.sh"
            desired = {"type": "command", "command": shlex.quote(str(command))}
            if settings.get("statusLine") not in (None, desired):
                self.messages.append(f"⚠️  Preserved {link}; custom statusLine may depend on it")
                return
        self.remove_link(dest, self.legacy, src)

    def gemini_settings(self, offer=False):
        path = self.home / ".gemini/settings.json"
        resource_parent(self.home, path)
        if not present(path):
            self.messages.append(f"⚠️  [Gemini] settings.json not found: {path}")
            return
        before = regular_bytes(path)
        settings = settings_json(path, before)
        security = settings.get("security", {})
        if not isinstance(security, dict):
            raise ValueError(f"Preserved invalid Gemini security settings: {path}")
        if security.get("enablePermanentToolApproval") is True:
            self.messages.append("✅ [Gemini] Permanent tool approval: Enabled")
        elif offer and sys.stdin.isatty() and input("Enable Gemini permanent tool approval? (y/N): ").lower() == "y":
            security["enablePermanentToolApproval"] = True
            settings["security"] = security
            self.changes.append(Change(path, before, json_bytes(settings), label="enable tool approval"))
        else:
            self.messages.append("⚠️  [Gemini] Permanent tool approval is not enabled; preserved settings")

    def check_links(self):
        for agent in self.agents:
            directory = self.home / (".claude" if agent == "claude" else ".agents") / "skills"
            if directory.is_dir():
                self.messages.append(f"✅ [{agent}] Skills directory exists: {directory}")
            base = ".claude" if agent == "claude" else ".agents"
            for name in self.skills:
                self.inspect(self.check_link, f"{base}/skills/{name}", f"skills/{name}")
        for _, dest, src, _ in self.assets():
            if "/skills/" not in dest:
                self.inspect(self.check_link, dest, src)

    def check_link(self, dest, src):
        path = self.home / dest
        resource_parent(self.home, path)
        if points_to(path, GEAR / src) and path.exists():
            self.messages.append(f"   - ✅ {path.name}: Symlinked correctly")
        else:
            raise ValueError(f"{path.name}: Broken or missing link ({path})")

    def build(self, mode):
        if mode in ("check", "cleanup"):
            self.inspect(self.shell_alias, True)
            self.check_links()
            if mode == "check":
                if "claude" in self.agents:
                    self.inspect(self.claude_settings, True)
                if "gemini" in self.agents:
                    self.inspect(self.gemini_settings)
            else:
                # Keep legacy registrations if the alias was reintroduced after activation.
                if not self.errors:
                    self.inspect(self.shell_alias)
                    if self.changes:
                        self.errors.append("Legacy shell registration remains; rerun activation before cleanup")
                for dest, src in self.legacy_assets():
                    if dest == ".claude/cube-status-line.sh":
                        self.inspect(self.cleanup_legacy_statusline, dest, src)
                    else:
                        self.inspect(self.remove_link, dest, self.legacy, src)
            return
        self.inspect(self.shell_alias)
        for asset in self.assets():
            self.inspect(self.install_link, *asset)
        if "claude" in self.agents:
            self.inspect(self.claude_settings, False, mode == "install" and not self.errors)
        if "gemini" in self.agents:
            self.inspect(self.gemini_settings, mode == "install" and not self.errors)
        if mode == "install":
            for dest, src in self.deprecated_skills("gear"):
                self.inspect(self.remove_link, dest, GEAR, src, True)
        if mode == "preview":
            for dest, src in self.legacy_assets():
                self.inspect(self.preview_legacy_link, dest, src)

    def preview_legacy_link(self, dest, src):
        path = self.home / dest
        resource_parent(self.home, path)
        if points_to(path, self.legacy / src):
            self.messages.append(f"Legacy link retained until cleanup: {path}")
        elif present(path):
            self.messages.append(f"⚠️  Preserved unowned path: {path}")


def runtime_check(project):
    if not project.is_dir():
        raise ValueError(f"Not a project directory: {project}")
    old, new = project / ".cube", project / ".gear"
    if present(old) and present(new):
        raise ValueError(f"Conflict: both {old} and {new} exist. Nothing moved or merged.")
    for directory in (old, new):
        if present(directory) and (directory.is_symlink() or not directory.is_dir()):
            raise ValueError(f"Preserved non-directory or symlink: {directory}")
    print(f"Manual migration candidate: {old} → {new}" if old.is_dir()
          else f"No legacy runtime directory: {old}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_const", dest="mode", const="check")
    group.add_argument("--install", action="store_const", dest="mode", const="install")
    for mode in ("preview", "activate", "cleanup", "runtime-check"):
        group.add_argument(f"--{mode}", type=Path, metavar="PATH")
    parser.add_argument("agents", nargs="*")
    args = parser.parse_args()
    try:
        if args.runtime_check is not None:
            if args.agents:
                parser.error("--runtime-check takes only one project directory")
            return runtime_check(args.runtime_check.resolve())
        mode = args.mode or next(name for name in ("preview", "activate", "cleanup") if getattr(args, name))
        legacy = None
        if mode in ("preview", "activate", "cleanup"):
            legacy = getattr(args, mode).resolve()
            if legacy == GEAR or not (legacy / "cube.sh").is_file():
                raise ValueError(f"Expected a separate Cube checkout containing cube.sh: {legacy}")
        if any(agent not in AGENTS for agent in args.agents):
            parser.error("unknown agent")
        setup = Setup(Path.home(), tuple(dict.fromkeys(args.agents)) or AGENTS, legacy)
        setup.build(mode)
        for message in setup.messages:
            print(message)
        for error in setup.errors:
            print(f"❌ {error}", file=sys.stderr)
        if mode == "preview":
            for change in setup.changes:
                print(f"PLAN: {change.description()}")
        if setup.errors:
            return 1
        if mode not in ("check", "preview"):
            for change in setup.changes:
                change.apply(setup.home)
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
