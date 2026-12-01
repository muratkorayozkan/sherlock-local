"""Current-user installer for the standalone Windows build."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tkinter as tk
from tkinter import messagebox
from zipfile import ZipFile

MARKER = ".sherlock-local-install"
SHORTCUT_SCRIPT = """
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($env:SHERLOCK_SHORTCUT)
$shortcut.TargetPath = $env:SHERLOCK_EXE
$shortcut.WorkingDirectory = Split-Path -Parent $env:SHERLOCK_EXE
$shortcut.Save()
"""


def install_path():
    return Path(os.environ["LOCALAPPDATA"]) / "Programs" / "SherlockLocal"


def shortcut_path():
    return Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Sherlock Local.lnk"


def ensure_owned(target):
    if target.exists() and not (target / MARKER).is_file():
        raise RuntimeError(f"Kurulum klasörü başka dosyalar içeriyor: {target}")


def create_shortcut(executable):
    shortcut = shortcut_path()
    shortcut.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "SHERLOCK_SHORTCUT": str(shortcut), "SHERLOCK_EXE": str(executable)}
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    subprocess.run([str(powershell), "-NoProfile", "-NonInteractive", "-Command",
                    "$ErrorActionPreference = 'Stop'; " + SHORTCUT_SCRIPT],
                   env=env, creationflags=subprocess.CREATE_NO_WINDOW, check=True, timeout=30)


def install():
    target = install_path()
    ensure_owned(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="SherlockLocal-", dir=target.parent, ignore_cleanup_errors=True) as work:
        staging = Path(work) / "new"
        backup = Path(work) / "previous"
        payload = Path(__file__).with_name("sherlock-payload.zip")
        # This archive is embedded at build time. No downloaded payloads are executed.
        with ZipFile(payload) as archive:
            archive.extractall(staging)
        executable = staging / "SherlockLocal.exe"
        if not executable.is_file():
            raise RuntimeError("Kurulum paketi eksik.")
        (staging / MARKER).touch()
        if target.exists():
            target.rename(backup)
        activated = False
        try:
            staging.rename(target)
            activated = True
            create_shortcut(target / executable.name)
        except Exception:
            if activated:
                target.rename(staging)
            if backup.exists():
                backup.rename(target)
            raise
    return target / executable.name


def uninstall():
    target = install_path()
    ensure_owned(target)
    if target.exists():
        shutil.rmtree(target)
    shortcut_path().unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--silent", action="store_true")
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args()
    if args.silent:
        try:
            uninstall() if args.uninstall else install()
        except Exception:
            return 1
        return 0

    root = tk.Tk()
    root.withdraw()
    try:
        if args.uninstall:
            if messagebox.askyesno("Sherlock Local", "Sherlock Local kaldırılsın mı?", parent=root):
                uninstall()
                messagebox.showinfo("Sherlock Local", "Uygulama kaldırıldı.", parent=root)
        else:
            if not messagebox.askokcancel(
                "Sherlock Local Kurulumu",
                "Sherlock Local bu Windows hesabına kurulacak. Açık Sherlock Local pencerelerini kapatın.",
                parent=root,
            ):
                return 0
            executable = install()
            if messagebox.askyesno("Sherlock Local", "Kurulum tamamlandı. Sherlock Local açılsın mı?", parent=root):
                os.startfile(executable)
    except Exception as error:
        messagebox.showerror("Sherlock Local", f"İşlem tamamlanamadı.\n\n{error}", parent=root)
        return 1
    finally:
        root.destroy()
    return 0


if __name__ == "__main__":
    sys.exit(main())
