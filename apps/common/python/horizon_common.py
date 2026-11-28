"""Funzioni comuni alle app Horizon OS (Specsheet, Neo Diagnostics, App Store)."""
import json
import os
import shutil
import subprocess

QML_DIR = "/usr/lib/horizon/qml"
NEO_PROFILE_FILE = "/run/horizon/neo-profile.json"


def run(cmd, timeout=20, check=False):
    """Esegue un comando e ne restituisce lo stdout ('' se il comando manca o fallisce)."""
    if isinstance(cmd, str):
        cmd = cmd.split()
    if not shutil.which(cmd[0]):
        return ""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (subprocess.TimeoutExpired, OSError):
        return ""
    if check and p.returncode != 0:
        return ""
    return p.stdout


def read(path, default=""):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return default


def neo_profile():
    """Profilo Neo rilevato all'avvio da horizon-neo-profile (None se non è un PC Neo)."""
    try:
        with open(NEO_PROFILE_FILE) as f:
            data = json.load(f)
        return data if data.get("profile") not in (None, "generic") else None
    except (OSError, ValueError):
        return None


def setup_qml_engine(engine):
    """Rende disponibile il modulo QML condiviso org.horizon.ui (anche dal sorgente, in sviluppo)."""
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (QML_DIR, os.path.join(here, "..", "qml")):
        if os.path.isdir(d):
            engine.addImportPath(os.path.abspath(d))


def human_bytes(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}".replace(".0 ", " ")
        n /= 1024
