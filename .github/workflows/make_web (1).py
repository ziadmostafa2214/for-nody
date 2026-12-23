"""Put this file next to your code, then run:  python make_web.py"""
import pathlib
import subprocess
import sys

SOURCE = next((p.name for p in sorted(pathlib.Path(".").glob("*.py")) if p.name != "make_web.py"), "your_code.py")


def replace(code, old, new):
    if code.count(old) != 1:
        sys.exit("Could not find exactly one: " + old.strip())
    return code.replace(old, new)


src = pathlib.Path(SOURCE)
if not src.exists():
    sys.exit("Put " + SOURCE + " in this folder (or change SOURCE in make_web.py).")

code = src.read_text(encoding="utf-8")
code = replace(code, "    def run(self):", "    async def run(self):")
code = replace(code, "            pygame.display.flip()\n",
               "            pygame.display.flip()\n            await asyncio.sleep(0)\n")
code = replace(code, "    App(parse_size(sys.argv[1:])).run()",
               "    asyncio.run(App(parse_size(sys.argv[1:])).run())")
header = '# /// script\n# dependencies = ["pygame-ce", "numpy"]\n# ///\nimport asyncio\n'

folder = pathlib.Path("bouquet")
folder.mkdir(exist_ok=True)
(folder / "main.py").write_text(header + code, encoding="utf-8")

subprocess.check_call([sys.executable, "-m", "pip", "install", "pygbag"])
subprocess.check_call([sys.executable, "-m", "pygbag", "--archive", "bouquet"])
print("\nDone. Upload this file to itch.io:", folder / "build" / "web.zip")
