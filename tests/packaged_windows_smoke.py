"""Native Windows packaged-EXE smoke: disposable repository, no personal data."""
import ctypes
import os
import pathlib
import subprocess
import tempfile
import time
import unittest
from ctypes import wintypes
from vault_history.agent import rpc

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXE = ROOT / "dist" / "VaultHistory" / "VaultHistory.exe"

def wait_for(predicate, seconds=30):
    deadline = time.monotonic() + seconds
    last = None
    while time.monotonic() < deadline:
        try:
            result = predicate()
            if result:
                return result
        except (OSError, ValueError, EOFError) as exc:
            last = exc
        time.sleep(.25)
    raise RuntimeError(f"Timed out waiting for application state: {last}")

def native_window(pid):
    windows = []
    u = ctypes.windll.user32
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u.GetWindowThreadProcessId.restype = wintypes.DWORD
    u.IsWindowVisible.argtypes = [wintypes.HWND]
    u.IsWindowVisible.restype = wintypes.BOOL
    u.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    u.GetWindowTextLengthW.restype = ctypes.c_int
    u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u.GetWindowTextW.restype = ctypes.c_int
    u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    u.PostMessageW.restype = wintypes.BOOL
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    @callback_type
    def visit(hwnd, unused):
        owner_pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(owner_pid))
        if owner_pid.value == pid and u.IsWindowVisible(hwnd):
            size = u.GetWindowTextLengthW(hwnd)
            title = ctypes.create_unicode_buffer(size + 1)
            u.GetWindowTextW(hwnd, title, size + 1)
            if title.value == "Vault History":
                windows.append(hwnd)
        return True
    u.EnumWindows(visit, 0)
    return windows[0] if windows else None

@unittest.skipUnless(os.name == "nt", "Windows only")
class PackagedSmoke(unittest.TestCase):
    def test_native_window_and_packaged_agent(self):
        self.assertTrue(EXE.is_file(), "Packaged executable missing")
        with tempfile.TemporaryDirectory(prefix="vault-timeline-preview-") as directory:
            root = pathlib.Path(directory)
            profile = root / "profile"
            profile.mkdir()
            source, repo, exports = (root / x for x in ("vault", "repo", "exports"))
            for p in (source, repo, exports):
                p.mkdir()
            (source / ".obsidian").mkdir()
            (source / ".obsidian" / "app.json").write_text("{}", encoding="utf8")
            (source / "Note.md").write_text("First version", encoding="utf8")
            process = subprocess.Popen([str(EXE), "--profile", str(profile)])
            try:
                hwnd = wait_for(lambda: native_window(process.pid))
                wait_for(lambda: rpc(profile, "status"))
                self.assertTrue(ctypes.windll.user32.IsWindowVisible(hwnd))
                rpc(profile, "unlock", password="disposable-only-packaged-test", remember=True)
                first = rpc(profile, "enroll", source=str(source), repo=str(repo), interval=10)
                self.assertEqual(first["state"], "complete")
                rpc(profile, "pause", minutes=None)
                (source / "Note.md").write_text("Second version", encoding="utf8")
                second = rpc(profile, "check")
                self.assertEqual(second["state"], "complete")
                directory = rpc(profile, "export", id=first["id"], parent=str(exports), selection=["Note.md"])
                self.assertEqual((pathlib.Path(directory) / "Note.md").read_text(encoding="utf8"), "First version")
                self.assertEqual((source / "Note.md").read_text(encoding="utf8"), "Second version")
                ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
                process.wait(timeout=20)
                status = rpc(profile, "status")
                self.assertEqual(status["count"], 2)
                self.assertTrue(status["policy"]["paused"])
                print("Packaged native window opened; closing it left the packaged agent running.")
                process = subprocess.Popen([str(EXE), "--profile", str(profile)])
                hwnd = wait_for(lambda: native_window(process.pid))
                self.assertTrue(ctypes.windll.user32.IsWindowVisible(hwnd))
                ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)
                process.wait(timeout=20)
                rpc(profile, "quit")
                print("Packaged agent preserved both versions and restored exact historical bytes.")
            finally:
                try:
                    rpc(profile, "quit")
                except Exception:
                    pass
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)

if __name__ == "__main__":
    unittest.main(verbosity=2)
