"""Build a one-file exe that carries a desktop shortcut's own name and icon.

Usage (double-click 打包.bat, or from the project root):
    .venv\\Scripts\\python.exe packaging\\make_exe.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
SPEC = ROOT / "packaging" / "wowfish.spec"
ICON_OUT = ROOT / "src" / "wowfish" / "assets" / "app.ico"

ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def _powershell(script: str) -> str:
    # The console defaults to the system code page; force UTF-8 out, or Chinese shortcut names
    # arrive as mojibake.
    preamble = "$OutputEncoding = [Console]::OutputEncoding = [System.Text.Encoding]::UTF8\n"
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", preamble + script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout


def shortcut_map() -> dict[str, Path]:
    """Desktop shortcut name -> the exe it points at, read through the shell's own parser."""
    script = r"""
$ErrorActionPreference = "SilentlyContinue"
$shell = New-Object -ComObject WScript.Shell
$dirs = @("$env:USERPROFILE\Desktop", "$env:USERPROFILE\OneDrive\Desktop", "$env:PUBLIC\Desktop")
foreach ($dir in $dirs) {
  if (-not (Test-Path $dir)) { continue }
  Get-ChildItem -LiteralPath $dir -Filter *.lnk | ForEach-Object {
    $link = $shell.CreateShortcut($_.FullName)
    if ($link.TargetPath -and (Test-Path $link.TargetPath)) {
      "$($_.BaseName)|$($link.TargetPath)"
    }
  }
}
"""
    found: dict[str, Path] = {}
    for line in _powershell(script).splitlines():
        if "|" not in line:
            continue
        name, _, target = line.rpartition("|")
        name, target = name.strip(), target.strip()
        if name and target:
            found.setdefault(name, Path(target))
    return found


def extract_icon(exe: Path, png: Path) -> bool:
    """The exe's own icon as a PNG, so Pillow can turn it into a multi-size .ico."""
    png.parent.mkdir(parents=True, exist_ok=True)
    script = (
        "Add-Type -AssemblyName System.Drawing; "
        f"$i = [System.Drawing.Icon]::ExtractAssociatedIcon('{exe.as_posix()}'); "
        f"if ($i) {{ $i.ToBitmap().Save('{png.as_posix()}', "
        "[System.Drawing.Imaging.ImageFormat]::Png); 'ok' }"
    )
    return "ok" in _powershell(script) and png.exists()


def main() -> int:
    pairs = shortcut_map()
    if not pairs:
        print("桌面上没有能找到目标的快捷方式。")
        return 1

    names = sorted(pairs)
    for index, name in enumerate(names, 1):
        print(f"{index:3d}. {name}")

    answer = input("\n输入序号（回车取消）: ").strip()
    if not answer:
        return 0
    try:
        picked = names[int(answer) - 1]
    except (ValueError, IndexError):
        print("序号不对。")
        return 1

    target = pairs[picked]
    print(f"\n目标程序 : {target}")
    print(f"输出名称 : {picked}.exe")

    icon_arg = ""
    png = ROOT / "build" / "_shortcut_icon.png"
    if extract_icon(target, png):
        from PIL import Image

        ICON_OUT.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(png) as img:
            img.convert("RGBA").save(ICON_OUT, format="ICO", sizes=ICO_SIZES)
        icon_arg = str(ICON_OUT)
        print(f"图标已提取: {ICON_OUT.relative_to(ROOT)}")
    else:
        print("图标提取失败，这次不带图标打包。")

    env = dict(os.environ)
    env["RIVER_APP_NAME"] = picked
    env["RIVER_APP_ICON"] = icon_arg

    print("\n开始打包，大约 1～2 分钟……\n")
    build = subprocess.run(
        [str(PYTHON), "-m", "PyInstaller", "--clean", "--noconfirm", str(SPEC)],
        cwd=ROOT,
        env=env,
    )
    if build.returncode != 0:
        print("\n打包失败，请看上面的输出。")
        return 1

    made = ROOT / "dist" / f"{picked}.exe"
    if made.exists():
        size_mb = made.stat().st_size / 1024 / 1024
        print(f"\n完成: dist\\{picked}.exe  ({size_mb:.0f} MB)")
        print("窗口标题会自动用这个文件名，重命名 exe 也会跟着变。")
        return 0
    print("\n打包结束，但没找到输出文件。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
