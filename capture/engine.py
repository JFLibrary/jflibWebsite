#!/usr/bin/env python3
"""Takes the pictures and the GIF of the game engine's page from a JFLib checkout, without opening a window.

    python capture/engine.py --jflib ../JFLib --patch             # build, bake, take everything into src/img/
    python capture/engine.py --jflib ../JFLib --only engine-town   # one of them again
    python capture/engine.py --jflib ../JFLib --no-build           # with the programs and worlds that are there

It needs ffmpeg and a graphics card with Vulkan. The first run bakes the town (about a quarter of an hour) and
the training area's models (about an hour); a later run bakes what is missing only.

engine-airdrop.gif is a row of pictures that game2 cannot take by itself yet: engine-airdrop.patch adds
"--munster-bilder DIR --nur abwurf_film" to it. --patch applies it to the checkout (git apply; nothing is
committed), and "git apply -R" with the same file takes it out again. Without it the GIF is left out.
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
IMG = HERE.parent / "src" / "img"
PATCH = HERE / "engine-airdrop.patch"
WIN = sys.platform == "win32"
TARGET, EXE = ("win", ".exe") if WIN else ("linux", "")
SIZE = (1280, 720)          # of the pictures on the page
GIF_SIZE = (640, 360)
RATE = 10                   # the GIF's pictures a second
STILL = 0.42                # which of the GIF's pictures stands still for people who ask for reduced motion (0 the first, 1 the last)

# name on the page: program, its arguments ({out}: where to), the file it writes
SHOTS = {
    "engine-game1": ("game1", ["--map-pictures", "{out}"], "gassen/bild_2.png"),
    "engine-town": ("game2", ["--ansichten", "{out}", "--nur", "rathaus", "--res", "2560x1440"], "rathaus_morgen.png"),
    "engine-heath": ("game2", ["--munster-bilder", "{out}", "--nur", "02_heide_weit", "--res", "2560x1440"], "02_heide_weit.png"),
    "engine-vehicle": ("game2", ["--munster-bilder", "{out}", "--nur", "fahr_a400m", "--res", "2560x1440"], "fahr_a400m_heck.png"),
    "engine-country": ("game2", ["--landstrich-bilder", "{out}", "--landstrich", "1912", "--nur", "luft_kleinstadt", "--res", "2560x1440"], "luft_kleinstadt.png"),
}
FILM = "engine-airdrop"


def run(cmd, cwd):
    print("> " + " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], cwd=cwd, check=True)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *[str(a) for a in args]], check=True)


def patched(jflib):
    return "abwurf_film" in (jflib / "apps/game2/src/t_abwurf_bilder.rs").read_text(encoding="utf-8")


def prepare(jflib, names):
    """the programs, then what they draw"""
    apps = (["modeltool", "game2"] if names - {"engine-game1"} else []) + (["game1"] if "engine-game1" in names else [])
    for app in apps:
        run([sys.executable, "build_rs.py", "app", app, "--target", TARGET, "--release"], jflib)
    if names - {"engine-game1"}:
        build = jflib / "build/release" / TARGET
        run([sys.executable, "apps/game2/tools/welt.py", "--stadt", "--release"], jflib)
        if names - {"engine-game1", "engine-town"}:
            run([sys.executable, "apps/game2/tools/munster.py", "--neu", "--modeltool", build / f"modeltool{EXE}", "--spiel", build / f"game2{EXE}"], jflib)


def report(out):
    print(f"{out.name}: {out.stat().st_size // 1024} KB", flush=True)


def take_shot(name, jflib, work):
    exe, args, file = SHOTS[name]
    out = work / name
    out.mkdir()
    run([jflib / "build/release" / TARGET / (exe + EXE)] + [a.format(out=out.as_posix()) for a in args], jflib)
    ffmpeg("-i", out / file, "-vf", "scale=%d:%d:flags=lanczos" % SIZE, "-q:v", 3, IMG / f"{name}.jpg")
    report(IMG / f"{name}.jpg")


def take_film(jflib, work):
    out = work / FILM
    out.mkdir()
    run([jflib / "build/release" / TARGET / f"game2{EXE}", "--munster-bilder", out.as_posix(), "--nur", "abwurf_film", "--film-rate", RATE, "--res", "1920x1080"], jflib)
    gif(out)


def gif(frames):
    n = len(list(frames.glob("abwurf_film_*.png")))
    if not n:
        raise RuntimeError("no pictures of the drop")
    size = "scale=%d:%d:flags=lanczos" % GIF_SIZE
    # (a little smoothing over time: the grain of the ground would double the file)
    calm = "hqdn3d=2:2:6:6,"
    ffmpeg("-framerate", RATE, "-i", frames / "abwurf_film_%03d.png", "-vf",
           calm + size + ",split[a][b];[a]palettegen=max_colors=128:stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle", "-loop", 0, IMG / f"{FILM}.gif")
    ffmpeg("-i", frames / ("abwurf_film_%03d.png" % round(STILL * (n - 1))), "-vf", size, IMG / f"{FILM}-still.png")
    print(f"{FILM}: {n} pictures, {n / RATE:.1f} s")
    report(IMG / f"{FILM}.gif")
    report(IMG / f"{FILM}-still.png")


def main(argv=None):
    ap = argparse.ArgumentParser(description="takes the pictures of the game engine's page")
    ap.add_argument("--jflib", required=True, type=Path, help="a JFLib checkout")
    ap.add_argument("--only", nargs="*", choices=[*SHOTS, FILM], help="names of pictures (default: all)")
    ap.add_argument("--patch", action="store_true", help="apply engine-airdrop.patch to the checkout first, if it is not in there")
    ap.add_argument("--no-build", action="store_true", help="take the programs and worlds as they are")
    a = ap.parse_args(argv)
    jflib = a.jflib.resolve()
    names = set(a.only or [*SHOTS, FILM])
    failed = []
    if FILM in names and not patched(jflib):
        if a.patch:
            run(["git", "apply", "--ignore-whitespace", PATCH], jflib)
        else:
            names.discard(FILM)
            failed.append(FILM)
            print(f"{FILM}: left out, this checkout does not have engine-airdrop.patch (--patch applies it)")
    if not a.no_build and names:
        prepare(jflib, names)
    with tempfile.TemporaryDirectory() as tmp:
        for name in [n for n in [*SHOTS, FILM] if n in names]:
            try:
                take_film(jflib, Path(tmp)) if name == FILM else take_shot(name, jflib, Path(tmp))
            except (RuntimeError, OSError, subprocess.SubprocessError) as e:
                failed.append(name)
                print(f"{name}: FAILED {e}")
    if failed:
        print("failed or left out: " + " ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
