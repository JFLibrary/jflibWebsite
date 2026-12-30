# jflibWebsite

**[jflib.org](https://jflib.org)** · [Discord](https://discord.gg/cX3jUxVvTm) · [JFLib](https://github.com/JFLibrary/JFLib)

The source of [jflib.org](https://jflib.org), the website of the [JFLib](https://github.com/JFLibrary/JFLib) GUI library.

```sh
python build.py --check     # the pages alone -> _site/
```

| Path | Contents |
| --- | --- |
| `src/pages/` | The pages: fields, a line `---`, then the content of `<main>` |
| `src/layout.html` | Head, top bar and footer of every page |
| `src/i18n/` | `strings.json` translates the layout and the texts of `site.js`; `LANG/PAGE.html` is a page translated into German, French, Italian or Spanish, built to `LANG/PAGE.html` (a page without one is built there in English with a note) |
| `src/examples/` | The code of the Examples page, a file per chapter of the Features page: `## English feature title {#key}`, then code blocks (`{-}`: no example). Built into the parts, order and texts of each language's Features page; the build stops when a feature and its example no longer name each other |
| `news/` | The News page: a file `0.2.3.md` per post, with the fields `title`, `date`, `summary` and, when wanted, `tag`, a line `---`, then Markdown (headings, lists, links, code, pictures from `src/img/`). `news/LANG/` holds translations; a post without one is shown in English with a note |
| `src/site.css`, `src/site.js` | Look and behaviour, no libraries |
| `src/img/`, `src/fonts/` | Screenshots, and the fonts with their licences |
| `apps.json` | Name, text, picture and link (product page or repository) of every app, used by the start page and the Apps page |
| `site.json` | The contact address on the legal pages |
| `jflib.lock` | The JFLib commit that the docs are built from: a state of `main`, so they may describe what no release has yet |
| `gallery.lock` | The JFLib commit that the Feature Gallery (`apps/showcase`) is built from; it may differ from that of the docs |
| `build.py` | Puts it together into `_site/`; `--check` checks links, anchors, images and HTML |
| `.github/workflows/pages.yml` | Builds every push, publishes `main` |
| `capture/` | Takes the screenshots and GIFs in `src/img/` from a built JFLib; run by hand on Windows, the results are checked in. `jfscript.py` takes those of the JFScript page from a built JFScript, on Linux too; `engine.py` those of the game engine's page, on a PC with a graphics card |

Python's standard library is all `build.py` needs. To include docs and gallery, build them in JFLib
checkouts at the commits in `jflib.lock` and `gallery.lock` and pass them in:

```sh
python build_rs.py site --out DOCS                                  # at jflib.lock
python build_rs.py app showcase --target web --web-mode scalar --release
python build_rs.py app showcase --target web --web-mode simd --release
python build.py --docs DOCS --gallery JFLIB/build/release/web/showcase --check
```

The Feature Gallery is JFLib's `apps/showcase`, in English. `data-demo` on a button opens it in a popup,
`data-demo="charts"` at one of its pages; `gallery/index.html?page=charts&style=macos&theme=dark` is the
same as a link (the names of the pages: `apps/showcase/src/pages.rs`).

To move the docs to a newer JFLib, put the new commit into `jflib.lock`, for the gallery into
`gallery.lock`. The workflow then builds the part once and keeps it under that commit. The threaded gallery variant is left out,
because it needs server headers GitHub Pages cannot send.

`--preview` asks search engines to stay away and shows a note in the footer. The site is launched
since 2026-11-09, so the workflow builds without it: robots.txt is open and names `sitemap.xml`,
every page has a canonical link and its language versions.
