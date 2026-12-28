"""Portable startup settings. Only config.example.json belongs in Git."""
import argparse
from dataclasses import dataclass, fields
from datetime import date
import json
import os
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Settings:
    port: int = 8765
    open_browser: bool = True
    data_dir: Path = ROOT / "private"
    codex_home: Path | None = None
    wsl_enabled: bool = True
    wsl_distro: str | None = None
    wsl_home: str | None = None
    reference_file: Path | None = None
    reference_date: date | None = None


def load_settings(config=None, **overrides):
    path = Path(config).expanduser().resolve() if config else ROOT / "config.local.json"
    raw = {}
    if config or path.exists():
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(raw, dict) or raw.keys() - {f.name for f in fields(Settings)}:
        raise ValueError("Use a JSON object with keys from config.example.json.")
    raw.update(overrides)
    for key in ("open_browser", "wsl_enabled"):
        if key in raw and type(raw[key]) is not bool:
            raise ValueError(f"{key} must be true or false.")
    if "port" in raw and (type(raw["port"]) is not int or not 0 <= raw["port"] <= 65535):
        raise ValueError("port must be an integer from 0 to 65535.")
    for key in ("codex_home", "data_dir", "reference_file", "wsl_home", "wsl_distro", "reference_date"):
        val = raw.get(key)
        if val is not None and (not isinstance(val, str) or not val.strip() or "\0" in val):
            raise ValueError(f"{key} must be a non-empty string or null.")
    if raw.get("wsl_home") and not PurePosixPath(raw["wsl_home"]).is_absolute():
        raise ValueError("wsl_home must be an absolute Linux path.")
    if bool(raw.get("reference_file")) != bool(raw.get("reference_date")):
        raise ValueError("Set reference_file and reference_date together.")
    if raw.get("reference_date"):
        try:
            raw["reference_date"] = date.fromisoformat(raw["reference_date"])
        except ValueError:
            raise ValueError("Use YYYY-MM-DD for reference_date.") from None
    # Relative paths travel with the config. The process environment keeps its
    # normal resolution rules when no home override is supplied.
    raw["data_dir"] = raw.get("data_dir") or "private"
    for key in ("codex_home", "data_dir", "reference_file"):
        if raw.get(key):
            raw[key] = (path.parent / Path(raw[key]).expanduser()).resolve()
    if not raw.get("codex_home"):
        raw["codex_home"] = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex").expanduser().resolve()
    if any(raw["data_dir"].is_relative_to(home)
           for home in (raw["codex_home"], (Path.home() / ".codex").resolve())):
        raise ValueError("Keep data_dir outside the Codex profile.")
    return Settings(**raw)


def startup(argv=None):
    parser = argparse.ArgumentParser(description="Run Project library on this computer.",
                                     argument_default=argparse.SUPPRESS)
    parser.add_argument("--config", type=Path, help="Settings file (default: config.local.json beside manager.py)")
    wsl = parser.add_mutually_exclusive_group()
    wsl.add_argument("--wsl", dest="wsl_distro", metavar="DISTRO", help="Scan the named WSL distribution")
    wsl.add_argument("--no-wsl", dest="wsl_enabled", action="store_false", help="Skip the WSL scan")
    parser.add_argument("--browser", dest="open_browser", action=argparse.BooleanOptionalAction,
                        help="Open a browser on startup")
    parser.add_argument("--port", type=int, help="Loopback port (0 selects an available port)")
    args = vars(parser.parse_args(argv))
    if "wsl_distro" in args:
        args["wsl_enabled"] = True
    try:
        return load_settings(**args)
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))
