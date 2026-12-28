"""Takes the pictures of the JFScript page from a built idedemo (JFLibrary/JFScript), headless.

    cargo build -p idedemo                           # in a JFScript checkout
    python capture/jfscript.py PATH/TO/JFSCRIPT      # -> src/img/jfscript-ide.png, jfscript-ide-de.png

The script in the picture is the one the page shows under "Your app’s objects, in the script".
"""
import subprocess
import sys
import tempfile
from pathlib import Path

IMG = Path(__file__).resolve().parent.parent / "src" / "img"

SCRIPT = """let mill = board.add("rect", 40, 40, 140, 60, text: "Mill")
let lake = board.add("ellipse", 60, 140, 180, 90, text: "Lake")

// properties of the app’s objects
lake.color = "#2a7fb8"
mill.x += 20

// an event of the app
board.on("selection_changed", fn(s) {
  if s == nil { return }
  s.move(10, 0)
  print("${s.text} is now at ${s.x}")
})
"""
GERMAN = {"Mill": "Mühle", "Lake": "See", "properties of the app’s objects": "Eigenschaften der Objekte der App",
          "an event of the app": "ein Ereignis der App", "is now at": "steht jetzt bei"}

# the first shape selected: the listener runs through; then a breakpoint in it and the second one
STEPS = """size 1440 660
wait 32
click "{run}"
wait 50
cmd 814 1
wait 50
focus #1048576
key ctrl+home
{down}key f9
wait 50
cmd 814 2
wait 50
dblclick listitem:"Global (2)"
wait 50
shot {out}
expect_nowarn
"""


def main():
    exe = next(p for n in ("idedemo", "idedemo.exe") if (p := Path(sys.argv[1]).resolve() / "target/debug" / n).is_file())
    for lang, run, name in (("en", "Run", "jfscript-ide.png"), ("de", "Ausführen", "jfscript-ide-de.png")):
        text = SCRIPT
        for a, b in GERMAN.items() if lang == "de" else ():
            text = text.replace(a, b)
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            (work / "main.jfs").write_text(text, encoding="utf-8", newline="\n")
            steps = STEPS.format(run=run, down="key down\n" * 10, out=(IMG / name).as_posix())
            (work / "shot.uis").write_text(steps, encoding="utf-8", newline="\n")
            subprocess.run([exe, "--theme", "light", "--lang", lang, "--scripts", work, "--script", work / "shot.uis"],
                           cwd=work, timeout=60, check=True)


if __name__ == "__main__":
    main()
