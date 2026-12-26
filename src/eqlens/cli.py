"""Render one formula. SVG by default. Inline PNG in iTerm2, WezTerm, and Kitty."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

from eqlens.constants import CONSTANTS, meaning
from eqlens.constants import defines as constant_defines
from eqlens.display import detect_display, display_png, write_file
from eqlens.engine import FONTS
from eqlens.legend import plain
from eqlens.render import FormulaError, render
from eqlens.symbolfile import load as load_symbols

_DEFAULT_URL = "http://127.0.0.1:8765"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="eqlens",
        description="Draw a mathtext formula as SVG or PNG. A terminal that can show images gets it inline.",
    )
    parser.add_argument("tex", nargs="*", help="formula, for example e^{i\\pi}+1=0")
    parser.add_argument("-o", "--output", help="write to this path instead of displaying. .png writes a PNG, anything else an SVG")
    parser.add_argument(
        "--format",
        choices=["svg", "png", "html", "glsl"],
        help="svg (default), png, html: the SVG in a fragment with Copy and Expand buttons, or glsl: a WebGL2 "
        "fragment shader that draws the formula, with a Shadertoy mainImage inside. Overrides the -o extension "
        "(.glsl and .frag pick glsl)",
    )
    parser.add_argument(
        "--url",
        default=os.environ.get("EQLENS_URL") or os.environ.get("MATHCAT_URL") or _DEFAULT_URL,
        help="eqlensd base URL. Use --local to skip it.",
    )
    parser.add_argument("--local", action="store_true", help="render in this process even if eqlensd is running")
    parser.add_argument("--dpi", type=int, default=220, help="PNG resolution")
    parser.add_argument("--color", default="#f2f2f7")
    parser.add_argument("--bg", default=None, help='opaque background such as #1c1c1e, or "transparent"')
    parser.add_argument("--theme", default=None, help="color theme: dark, grok, light, paper, nord, tokyo, solarized-dark, solarized-light, rose-pine, mono-dark, mono-light")
    parser.add_argument("--themes", action="store_true", help="list built-in color themes, and exit")
    parser.add_argument("--font", choices=sorted(FONTS), default="sans", help="sans (default), serif, stix, or cm")
    parser.add_argument(
        "--display",
        choices=["auto", "iterm", "kitty", "text", "cells", "file"],
        default="auto",
        help="text draws the formula in braille dots, for a terminal that cannot paint a picture; "
        "auto does that too, and then writes the file. cells prints the same drawing as JSON",
    )
    parser.add_argument(
        "--comment",
        metavar="STYLE",
        help="print the formula in dots as a comment for a source file. STYLE is a file name, an ending such as "
        "py or rs, or a comment mark such as '#' or '//'",
    )
    parser.add_argument(
        "--burn",
        metavar="FILE",
        help="put that comment at the head of FILE, under a #! line. A block for the same formula is replaced, not added twice",
    )
    parser.add_argument(
        "--diagram",
        metavar="STYLE",
        choices=("dark", "light", "plain"),
        help="print the formula as a Mermaid flowchart, each symbol in its ledger color: what goes in, what is done, "
        "what comes out. STYLE is dark, light, or plain (no theme, for a page that sets its own). With -o it is "
        "written to that file, as a fenced block when the file ends in .md",
    )
    parser.add_argument(
        "--direction", choices=("LR", "TB", "RL", "BT"), default="LR", help="with --diagram: which way it runs. Default LR"
    )
    parser.add_argument("--width", type=int, default=None, help="with --comment or --burn: the longest line. Default 78")
    parser.add_argument("--columns", type=int, default=None, help="with --display text: how wide to draw. Default: the terminal")
    parser.add_argument(
        "--legend",
        action="store_true",
        help="color Greek letters and add a ledger that names them, accents, subscripts, and superscripts",
    )
    parser.add_argument(
        "--brief",
        action="store_true",
        help="--legend without the plain subscripts and powers: only the rows with something to say",
    )
    parser.add_argument(
        "--tips",
        action="store_true",
        help="SVG only: also show a browser tooltip with the name and meaning when a symbol is pointed at",
    )
    parser.add_argument(
        "--define",
        action="append",
        default=[],
        metavar="KEY=MEANING",
        help="say what a symbol means here, for example 'P=what one token can carry'; repeat for more",
    )
    parser.add_argument(
        "--constant",
        action="append",
        default=[],
        metavar="NAME",
        help="a constant from the built-in table, such as c, k_B, or Lambda: its symbol gets the meaning and the "
        "value. 'KEY=NAME' when the formula writes it differently. --constants lists the table",
    )
    parser.add_argument("--constants", action="store_true", help="list the constants the library knows, and exit")
    parser.add_argument(
        "--symbols",
        action="append",
        default=[],
        metavar="FILE.json",
        help="a symbols file: the meanings and tiers of one paper's symbols, used wherever a symbol appears. "
        "--define and --tier win over it",
    )
    parser.add_argument(
        "--tier",
        action="append",
        default=[],
        metavar="KEY=FORMULA",
        help="what a symbol is made of, drawn under its row as a formula of its own, for example "
        "'P=A_eA_e^\\top'; repeat for more. A symbol inside a tier can have a tier too",
    )
    parser.add_argument(
        "--known",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="open symbols whose meaning is a well-known formula, such as h bar into h over 2 pi. "
        "On by default for html, where tiers start shut; off for svg and png",
    )
    parser.add_argument("--no-credit", action="store_true", help="leave the small eqlens mark off an SVG card")
    parser.add_argument(
        "--no-plot",
        action="store_true",
        help="html only: keep the words in the card under a symbol and leave the plot out. For a formula of matrices "
        "or tensors, which reads as arithmetic but is not a curve",
    )
    parser.add_argument(
        "--link",
        action="append",
        default=[],
        metavar="KEY=URL [WORDS]",
        help="html only: put a link in the card under a symbol, to a video or a page that explains it. The words "
        "after the URL are what the link says; without them it says the site's name. The symbol needs a ledger row",
    )
    parser.add_argument(
        "--op",
        action="append",
        default=[],
        metavar="KEY=KIND [WIDTHS]",
        help="what kind of network operator a symbol is, for example '\\mathrm{FFN}=swiglu 5376>14336>5376', "
        "'\\mathrm{Norm}=rmsnorm', or 'g=gate'. The ledger says it in words, and in html the card under the symbol "
        "draws it: a feed-forward net as blocks with the widths to scale, a norm or a gate as bars. Kinds: swiglu, "
        "silu, gelu, relu, sigmoid, tanh (with widths, a feed-forward net that uses it), rmsnorm, layernorm, gate, "
        "scale, shift",
    )
    parser.add_argument(
        "--no-pop",
        action="store_true",
        help="html only: leave out the card that opens under a symbol when it is pointed at. The card says what the "
        "symbol means and, when the formula can be worked out, plots the result as that symbol alone changes. "
        "--set, --expr, and --solve shape that plot as they shape a bench",
    )
    parser.add_argument(
        "--introspect",
        action="store_true",
        help="ask Claude what the parts of the formula mean and draw them as --define items. "
        "Needs `pip install 'eqlens[ai]'` and ANTHROPIC_API_KEY. Implies --brief unless --legend is given",
    )
    parser.add_argument("--context", default="", help="with --introspect: a sentence on where the formula comes from")
    parser.add_argument(
        "--inspect",
        action="store_true",
        help="print what is in the formula as JSON and draw nothing. With --introspect, the JSON carries Claude's "
        "meanings as --define items, so they can be kept and drawn again without asking",
    )
    parser.add_argument(
        "--bench",
        action="append",
        default=[],
        metavar="FILE",
        help="write a bench: the formula as something to work by hand, each symbol in its ledger color. The ending "
        "picks the kind: .xlsx a workbook, .html a page with sliders, .py a ManimGX scene, .json the spec to keep. "
        "Repeat for more. Nothing is drawn unless -o is given too. .xlsx needs `pip install 'eqlens[bench]'`",
    )
    parser.add_argument(
        "--expr",
        metavar="'OUT = EXPRESSION'",
        help="with --bench: how to work the formula out, when it cannot be read as written or you want one case of "
        "it, for example 'E = sqrt((p*c)**2 + (m*c**2)**2)'. Each symbol goes under its plain name: sigma, m_1, k_B",
    )
    parser.add_argument("--solve", metavar="KEY", help="with --bench: turn the formula round to give this symbol")
    parser.add_argument(
        "--set",
        action="append",
        default=[],
        metavar="KEY=VALUE[:MIN:MAX[:UNIT]]",
        help="with --bench: a symbol's number, and the range to explore, for example '\\sigma=1:0.2:3'; repeat for more. A symbol that moves in steps takes the step after its range: 'n=0:0:10/1'",
    )
    parser.add_argument("--sweep", metavar="KEY", help="with --bench: the symbol along the bottom of the plot")
    parser.add_argument(
        "--spec",
        metavar="FILE.json",
        help="with --bench: build from a spec that --bench FILE.json kept. No formula is needed on the command line",
    )
    parser.add_argument(
        "--read",
        action="store_true",
        help="print the whole formula in words, the way it is said aloud, and draw nothing",
    )
    parser.add_argument(
        "--note",
        action="append",
        default=[],
        help="a short intuitive note in fine print under the formula; repeat for more lines",
    )
    args = parser.parse_args(argv)
    if args.constants:
        for name, (symbol, _what, _exact, _value) in CONSTANTS.items():
            print(f"{name:<10} {symbol:<14} {plain(meaning(name))}")
        return 0
    if args.themes:
        from eqlens.themes import list_themes

        for item in list_themes():
            print(f"{item['name']:<18} {item['mode']:<6} {item['card']}  {item['label']}")
        return 0
    if args.spec and not args.bench:
        parser.error("--spec needs --bench FILE to say what to write")
    if args.spec:
        try:
            return _bench(None, args, {})
        except FormulaError as exc:
            print(f"eqlens: {exc}", file=sys.stderr)
            return 1
    if not args.tex:
        parser.error("give a formula")
    tex = " ".join(args.tex).strip()
    args.shared = []
    if args.read:
        from eqlens.speech import read

        print(read(tex))
        return 0
    named = list(args.constant)
    try:
        # An operator's words go where a define goes, so the dots, a comment, and a bench say them too.
        from eqlens.arch import defines as operator_defines

        args.define = operator_defines(args.op) + args.define
    except FormulaError as exc:
        print(f"eqlens: {exc}", file=sys.stderr)
        return 1

    mode = args.display
    if args.output:
        mode = "file"
    elif mode == "auto":
        mode = detect_display() if sys.stdout.isatty() else "stdout"
    # A shader is source code: a terminal shows it as text, not as a picture.
    if args.format == "glsl" and mode in ("iterm", "kitty"):
        mode = "stdout"
    # A terminal paints pixels, so inline display is always PNG.
    if mode in ("iterm", "kitty"):
        fmt = "png"
    else:
        name = (args.output or "").lower()
        fmt = args.format or (
            "png"
            if name.endswith(".png")
            else "html"
            if name.endswith((".html", ".htm"))
            else "glsl"
            if name.endswith((".glsl", ".frag"))
            else "svg"
        )

    try:
        if args.symbols:
            book = load_symbols(args.symbols)
            args.shared = book["shared"]
            args.tier = book["tier"] + args.tier
        if args.introspect:
            from eqlens.introspect import introspect

            found = introspect(
                tex, context=args.context, define=args.define, tier=args.tier, constant=args.constant, shared=args.shared
            )
            args.define = found["define"]
            args.constant = []
            args.tier = found["tier"]
            if not args.legend:
                args.brief = True
            headline = ": ".join(part for part in (found["name"], found["about"]) if part)
            if headline and not args.note and not args.inspect:
                args.note = [headline if _plain_note(headline) else found["about"]]
            if args.inspect:
                print(json.dumps(found, ensure_ascii=False, indent=2))
                return 0
            if args.bench:
                from eqlens.introspect import workable

                asked = workable(tex, context=args.context)
                asked.update(name=found["name"], about=asked["why"] or found["about"])
                args.constant = named
                # The constants come back as numbers, so their define lines are not wanted twice.
                args.define = [item for item in found["define"] if item not in constant_defines(named)]
                done = _bench(tex, args, asked)
                if done or not args.output:
                    return done
                args.define, args.constant = found["define"], []
        elif args.inspect:
            from eqlens.introspect import inspect

            found = inspect(tex, args.define, args.tier, constant=args.constant, shared=args.shared)
            print(json.dumps(found, ensure_ascii=False, indent=2))
            return 0
        elif args.bench:
            done = _bench(tex, args, {})
            if done or not args.output:
                return done
        if args.diagram:
            from eqlens.diagram import diagram, fenced

            found = diagram(
                tex, style=args.diagram, direction=args.direction, define=args.define,
                legend=args.legend or args.brief, solve=args.solve,
            )
            if not found["mermaid"]:
                raise FormulaError(found["why"])
            if not found["fits"]:
                print(f"eqlens: {found['why']}", file=sys.stderr)
            if args.output:
                with open(args.output, "w", encoding="utf-8") as handle:
                    handle.write(fenced(found["mermaid"]) if args.output.lower().endswith((".md", ".markdown")) else found["mermaid"])
                print(os.path.abspath(args.output))
            else:
                print(found["mermaid"], end="")
            return 0
        if args.comment or args.burn:
            from eqlens.text import WIDTH, burn, comment

            options = dict(
                width=args.width if args.width is not None else WIDTH, legend=args.legend, brief=args.brief,
                define=args.define, tier=args.tier, constant=args.constant, shared=args.shared, notes=args.note,
                font=args.font,
            )
            if args.burn:
                try:
                    done = burn(args.burn, tex, style=args.comment, **options)
                except OSError as exc:
                    raise FormulaError(f"--burn {args.burn}: {exc.strerror or exc}") from exc
                print(f"{done}: {os.path.abspath(args.burn)}")
            else:
                print(comment(tex, args.comment, **options), end="")
            return 0
        # A terminal with no picture protocol still gets to see the formula, in dots, above the file's path.
        plain = args.display == "auto" and mode == "file" and not args.output and sys.stdout.isatty()
        if mode in ("text", "cells") or (plain and fmt in ("svg", "png")):
            shown = _text(tex, args, mode)
            if mode in ("text", "cells"):
                print(shown, end="")
                return 0
            print(shown)
        data = _render(tex, fmt, args)
    except FormulaError as exc:
        print(f"eqlens: {exc}", file=sys.stderr)
        return 1

    if args.output:
        with open(args.output, "wb") as handle:
            handle.write(data)
        print(os.path.abspath(args.output))
    elif mode == "stdout":
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    elif mode == "file":
        print(write_file(data, "." + fmt))
    else:
        display_png(data, mode, sys.stdout.buffer)
    return 0


def _text(tex: str, args, mode: str) -> str:
    """The formula in braille dots with its ledger in words, or the same as JSON for ``cells``."""
    import shutil

    from eqlens.text import ansi, cells

    columns = args.columns if args.columns is not None else max(20, min(400, shutil.get_terminal_size().columns - 1))
    found = cells(
        tex, columns=columns, legend=args.legend, brief=args.brief, define=args.define, tier=args.tier,
        constant=args.constant, shared=args.shared, notes=args.note, font=args.font,
    )
    if mode == "cells":
        return json.dumps(found, ensure_ascii=False) + "\n"
    shown = ansi(found, color=sys.stdout.isatty() and not os.environ.get("NO_COLOR"))
    if not found["fits"]:
        shown += "\n  Drawn small to fit. A wider terminal draws it larger.\n"
    return shown


def _bench(tex: str | None, args, asked: dict) -> int:
    """Write every --bench file. ``asked`` is what Claude said, when it was asked."""
    from eqlens.bench import KINDS, build, load, make

    for path in args.bench:
        if os.path.splitext(path)[1].lower() not in KINDS:
            raise FormulaError(f"--bench {path}: a bench file ends in .xlsx, .html, .py, or .json")
    if args.spec:
        try:
            with open(args.spec, encoding="utf-8") as handle:
                spec = load(json.load(handle))
        except OSError as exc:
            print(f"eqlens: cannot read {args.spec}: {exc.strerror}", file=sys.stderr)
            return 1
        except json.JSONDecodeError:
            print(f"eqlens: {args.spec} is not JSON", file=sys.stderr)
            return 1
        except FormulaError as exc:
            print(f"eqlens: {exc}", file=sys.stderr)
            return 1
    else:
        spec = build(
            tex,
            expr=args.expr or asked.get("expr"),
            solve=args.solve,
            sets=args.set,
            hints=asked.get("hints", ()),
            sweep=args.sweep or asked.get("sweep") or None,
            define=args.define,
            tier=args.tier,
            constant=args.constant,
            shared=args.shared,
            name=asked.get("name", ""),
            about=asked.get("about", ""),
            notes=args.note,
            theme=args.theme,
        )
    for path in args.bench:
        print(make(spec, path, font=args.font))
    return 0


def _plain_note(text: str) -> bool:
    """A note is mathtext, so a stray ``$`` in a sentence would break it."""
    return "$" not in text


def _render(tex: str, fmt: str, args) -> bytes:
    options = {
        "dpi": args.dpi,
        "color": args.color,
        "bg": args.bg,
        "theme": args.theme,
        "legend": args.legend,
        "brief": args.brief,
        "tips": args.tips,
        "tier": args.tier,
        "credit": not args.no_credit,
        "known": args.known,
        "constant": args.constant,
        "shared": args.shared,
        "notes": args.note,
        "define": args.define,
        "font": args.font,
    }
    if fmt == "html":
        # The daemon does not take these, so a drawing that needs them is made here.
        extra = {
            "pop": False if args.no_pop else "words" if args.no_plot else True, "sets": args.set, "expr": args.expr,
            "solve": args.solve, "link": args.link, "op": args.op,
        }
        if args.no_pop or args.no_plot or args.set or args.expr or args.solve or args.link or args.op:
            return render(tex, fmt, **options, **extra)
    if not args.local and args.url and _healthy(args.url):
        data = _fetch(args.url, tex, fmt, options)
        if data is not None:
            return data
    return render(tex, fmt, **options)


def _healthy(url: str) -> bool:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/health", timeout=0.3) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def _fetch(url: str, tex: str, fmt: str, options: dict) -> bytes | None:
    """Ask eqlensd. None means it is an older eqlensd that cannot draw this, so draw here."""
    body = json.dumps({"tex": tex, **options}).encode("utf-8")
    request = urllib.request.Request(
        url.rstrip("/") + "/" + fmt,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read()
            current = response.headers.get("X-Eqlens-Card") == "1"
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        detail = exc.read().decode("utf-8", "replace")
        try:
            detail = json.loads(detail).get("error", detail)
        except json.JSONDecodeError:
            pass
        raise FormulaError(detail) from exc
    if not current:
        return None
    return data


if __name__ == "__main__":
    raise SystemExit(main())
