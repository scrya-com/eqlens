r"""The operators of a neural network, and the picture each one gets in its card.

A formula from a model's architecture names what is done, not how:
``h + g \odot \mathrm{FFN}(\mathrm{Norm}(h))``. Its parts are layers and
vectors, so there is no curve of "the result" to draw. Each operator still has
one picture that shows what it does, and the card under its symbol draws it.

Which picture, and why:

- A feed-forward net gets a block diagram, with the widths drawn to scale: in,
  widen, bend, narrow, out. What a reader cannot see in ``FFN`` is its shape,
  so the shape is the picture. SwiGLU is drawn as it is built: two copies are
  widened, SiLU bends one, the two are multiplied entry by entry, and a third
  matrix narrows the product. The card walks the stages one at a time.
- An activation (SiLU, GELU, ReLU, sigmoid, tanh) gets its curve: it is a
  function of one number, as exp and ln are, and is drawn the way they are.
- A norm gets bars, an example vector before and after. The vector going in
  grows and shrinks, and what comes out stays the same size. That is all a
  norm is for, and a curve cannot show it.
- An elementwise product gets three sets of bars: one side, the other, and the
  product, lit one entry at a time, because "matching entries" is the idea.
- A gate, a scale used as ``1 + scale``, and a shift get the same bars as a
  norm: an example vector, and what the symbol does to it as it crosses its
  range. At 0 a scale and a shift change nothing, which is where a zero-init
  layer starts.

Nothing is guessed. ``\mathrm{SiLU}`` and ``\mathrm{RMSNorm}`` say what they
are, so they are recognised by name. ``\mathrm{FFN}`` and ``\mathrm{Norm}`` do
not say which kind or how wide: they get words, and a picture only when an
``op`` item says the rest. The vectors in the bars are examples and are
labelled so; they are fixed, not random, so a card is the same every time.

``op`` items are ``"KEY=KIND"``, with widths after the kind for a feed-forward
net::

    \mathrm{FFN}=swiglu 5376>14336>5376
    \mathrm{MLP}=gelu 768>3072>768
    \mathrm{Norm}=rmsnorm
    g_f=gate
    s_f=scale
    b_f=shift
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass

from eqlens.engine import FormulaError

__all__ = ["KINDS", "NAMES", "Op", "applied", "attach", "defines", "named", "parse", "refusal", "scalar", "word"]

# The steps a bar picture is drawn at. Fewer than a curve's: each step carries two whole vectors.
STEPS = 24
_CURVE = 48


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


# An activation: what it is called, the function, and what it does in plain words.
_ACTS = {
    "silu": ("SiLU", lambda x: x * _sigmoid(x),
             "$x$ times sigmoid of $x$. A large value passes, a negative one is let through a little, and the bend is smooth. Also called swish."),
    "gelu": ("GELU", lambda x: 0.5 * x * (1.0 + math.erf(x / math.sqrt(2.0))),
             "$x$ times the chance that a bell-curve number is below $x$. A large value passes and a negative one is let through a little."),
    "relu": ("ReLU", lambda x: max(0.0, x), "A positive value passes unchanged. A negative one becomes 0."),
    "sigmoid": ("sigmoid", _sigmoid, "Squeezes any number into the range 0 to 1. 0 goes to one half."),
    "tanh": ("tanh", math.tanh, "Squeezes any number into the range -1 to 1. 0 stays 0."),
}
_NORMS = {
    "rmsnorm": ("RMSNorm", "Divides a vector by its root mean square: a typical entry comes out at size 1, whatever size came in."),
    "layernorm": ("LayerNorm", "Takes the mean off a vector and divides by its spread: what comes out has mean 0 and spread 1."),
}
_MOVES = {
    "gate": "A gate: it multiplies what follows, entry by entry. At 0 nothing gets through, at 1 all of it does.",
    "scale": "A scale, used as 1 + scale. At 0 nothing changes, which is where a zero-init layer starts.",
    "shift": "A shift: it is added to every entry. At 0 nothing changes, which is where a zero-init layer starts.",
}
KINDS = ("swiglu", *_ACTS, *_NORMS, *_MOVES)

_UNSAID = "Which kind is not said here."
# A word a formula sets upright: how it is said, what it means, and the kind it names when it names one.
NAMES = {
    "FFN": ("feed-forward net", f"A layer that widens a vector, bends it, and narrows it again. {_UNSAID}", None),
    "MLP": ("feed-forward net", f"A layer that widens a vector, bends it, and narrows it again. {_UNSAID}", None),
    "Norm": ("normalization", f"Brings a vector to a standard size. {_UNSAID}", None),
    "RMSNorm": ("RMS norm", _NORMS["rmsnorm"][1], "rmsnorm"),
    "LayerNorm": ("layer norm", _NORMS["layernorm"][1], "layernorm"),
    "SiLU": ("SiLU", _ACTS["silu"][2], "silu"),
    "Swish": ("swish", _ACTS["silu"][2], "silu"),
    "GELU": ("GELU", _ACTS["gelu"][2], "gelu"),
    "ReLU": ("ReLU", _ACTS["relu"][2], "relu"),
}
_WORD = re.compile(r"\\(?:mathrm|text|operatorname|mathsf)\s*\{\s*([A-Za-z]+)\s*\}")
_WIDTHS = re.compile(r"^\d+(?:(?:->|>|→)\d+)*$")

# Example vectors. Fixed, so a card is the same every time it is drawn.
_VECTOR = (0.9, -1.6, 0.4, 1.3, -0.5, -1.1, 0.7, 1.5)
_LEFT = (1.2, -0.8, 0.5, 1.6, -1.4, 0.9)
_RIGHT = (1.0, 0.5, 0.0, 0.75, 0.25, 1.2)


def word(key: str) -> str | None:
    """The word in ``\\mathrm{FFN}``, when the symbol is one upright word and nothing more."""
    found = _WORD.fullmatch((key or "").strip())
    return found.group(1) if found else None


def named(tex: str) -> list[tuple[str, str, str]]:
    """The operators ``tex`` names, in order, once each: ``(key, spoken, meaning)``."""
    found, seen = [], set()
    for match in _WORD.finditer(tex or ""):
        name = match.group(1)
        if name in NAMES and name not in seen:
            seen.add(name)
            found.append((match.group(0), NAMES[name][0], NAMES[name][1]))
    return found


@dataclass
class Op:
    """One ``op`` item: the symbol, its kind, and the widths of a feed-forward net."""

    key: str
    kind: str
    widths: tuple[int, ...] = ()

    @property
    def net(self) -> bool:
        return bool(self.widths)


def parse(items: Sequence[str]) -> list[Op]:
    """Read ``"KEY=KIND"`` and ``"KEY=KIND IN>HIDDEN>OUT"`` items."""
    found = []
    for item in items or ():
        key, sep, rest = (item or "").partition("=")
        key, parts = key.strip().strip("$").strip(), rest.split()
        if not sep or not key or not parts:
            raise FormulaError(r"--op takes KEY=KIND, for example '\mathrm{FFN}=swiglu 5376>14336>5376'")
        kind = parts[0].lower()
        if kind not in KINDS:
            raise FormulaError(f"--op {key}: {parts[0]} is not a kind it knows. It knows: " + ", ".join(KINDS))
        widths: tuple[int, ...] = ()
        if len(parts) > 1:
            if len(parts) > 2 or not _WIDTHS.match(parts[1]):
                raise FormulaError(f"--op {key}: after the kind come the widths, as in 5376>14336>5376")
            if kind != "swiglu" and kind not in _ACTS:
                raise FormulaError(f"--op {key}: {kind} takes no widths. Only a feed-forward net has them")
            widths = tuple(int(n) for n in re.split(r"->|>|→", parts[1]))
            if len(widths) != 3 or min(widths) < 1:
                raise FormulaError(f"--op {key}: a feed-forward net has three widths: in, hidden, and out")
        elif kind == "swiglu":
            raise FormulaError(f"--op {key}: swiglu needs its widths, as in swiglu 5376>14336>5376")
        found.append(Op(key, kind, widths))
    return found


def _meaning(op: Op) -> str:
    if op.net:
        first, hidden, last = op.widths
        kind = "A SwiGLU feed-forward net" if op.kind == "swiglu" else f"A feed-forward net with {_ACTS[op.kind][0]}"
        return f"{kind}: {first} numbers in, {hidden} inside, {last} out."
    if op.kind in _ACTS:
        return _ACTS[op.kind][2]
    if op.kind in _NORMS:
        return _NORMS[op.kind][1]
    return _MOVES[op.kind]


def defines(items: Sequence[str]) -> list[str]:
    """The ``op`` items as ``"KEY=meaning"`` lines, so every drawing says in words what the card shows.

    They go before the caller's own ``define`` items, which win for the same symbol.
    """
    return [f"{op.key}={_meaning(op)}" for op in parse(items)]


def _short(x: float) -> float:
    return round(x, 3) + 0.0


def _rms(values: Sequence[float]) -> float:
    return math.sqrt(sum(v * v for v in values) / len(values))


def _curve(kind: str) -> dict:
    name, apply, _hint = _ACTS[kind]
    lo, hi = -5.0, 5.0
    ys = [float(f"{apply(lo + (hi - lo) * step / _CURVE):.5g}") for step in range(_CURVE + 1)]
    return {"lo": lo, "hi": hi, "at": 1.0, "ys": ys, "out": name, "ax": "what goes in", "u": "", "ou": "", "op": {"k": "curve"}}


def _bars(kind: str, glyph: str) -> dict:
    """An example vector going in and coming out, at each step of what is swept."""
    size = _rms(_VECTOR)
    base = [v / size for v in _VECTOR]
    if kind == "rmsnorm":
        lo, hi, at = 0.4, 2.5, 2.0
        ax, out, before, after = "RMS going in", "RMS coming out", "an example going in", "coming out"
    elif kind == "layernorm":
        lo, hi, at = 0.4, 2.5, 2.0
        ax, out, before, after = "spread in", "spread out", "an example going in", "coming out"
    elif kind == "gate":
        lo, hi, at = 0.0, 1.0, 0.5
        ax, out, before, after = "", "share kept", "an example going in", "what gets through"
    elif kind == "scale":
        lo, hi, at = -1.0, 1.0, 0.0
        ax, out, before, after = "", f"multiplied by 1 + {glyph}", "an example going in", "coming out"
    else:
        lo, hi, at = -1.0, 1.0, 0.0
        ax, out, before, after = "", "added to each", "an example going in", "coming out"
    ins, outs, ys = [], [], []
    for step in range(STEPS + 1):
        x = lo + (hi - lo) * step / STEPS
        if kind == "rmsnorm":
            came = [x * v for v in base]
            went = [v / _rms(came) for v in came]
            y = _rms(went)
        elif kind == "layernorm":
            # The mean rides along with the size, so there is a mean for the norm to take off.
            came = [x * (v + 0.6) for v in base]
            mean = sum(came) / len(came)
            spread = _rms([v - mean for v in came])
            went = [(v - mean) / spread for v in came]
            x, y = spread, 1.0
        elif kind == "gate":
            came, went, y = base, [x * v for v in base], x
        elif kind == "scale":
            came, went, y = base, [(1.0 + x) * v for v in base], 1.0 + x
        else:
            came, went, y = base, [v + x for v in base], x
        ins.append([_short(v) for v in came])
        outs.append([_short(v) for v in went])
        ys.append(float(f"{y:.5g}"))
        if step == 0:
            first = x
    top = max(abs(v) for frame in ins + outs for v in frame)
    if kind == "layernorm":
        lo, hi, at = first, x, first + (x - first) * (at - lo) / (hi - lo)
    card = {"lo": _short(lo), "hi": _short(hi), "at": _short(at), "ys": ys, "out": out, "u": "", "ou": "",
            "op": {"k": "vec", "a": ins, "b": outs, "m": _short(top), "la": before, "lb": after}}
    if ax:
        card["ax"] = ax
    return card


def _product() -> dict:
    product = [_short(a * b) for a, b in zip(_LEFT, _RIGHT)]
    return {
        "lo": 1, "hi": len(product), "at": 1, "st": 1, "ys": product, "out": "product", "ax": "entry", "u": "", "ou": "",
        "op": {"k": "odot", "a": list(_LEFT), "b": list(_RIGHT), "p": product, "m": max(abs(v) for v in _LEFT + _RIGHT),
               "la": "one side, an example", "lb": "the other", "lp": "the product"},
    }


def _count(n: int) -> str:
    for size, name in ((1e9, "billion"), (1e6, "million"), (1e3, "thousand")):
        if n >= size:
            return f"{n / size:.3g} {name}"
    return str(n)


def _net(op: Op) -> dict:
    first, hidden, last = op.widths
    gated = op.kind == "swiglu"
    act = "silu" if gated else op.kind
    name, apply, _hint = _ACTS[act]
    weights = (2 * first + last) * hidden if gated else (first + last) * hidden
    ratio = f"{hidden / first:.3g}"
    wider = f"{ratio} times as wide" if hidden >= first else f"{ratio} times the width"
    if gated:
        say = [
            f"In: a vector of {first} numbers.",
            f"Two matrices each take it to {hidden} numbers, {wider}.",
            f"{name} bends one copy. The two are multiplied entry by entry.",
            f"A third matrix brings it to {last} numbers. About {_count(weights)} weights.",
        ]
    else:
        say = [
            f"In: a vector of {first} numbers.",
            f"A matrix takes it to {hidden} numbers, {wider}.",
            f"{name} bends each of the {hidden} numbers on its own.",
            f"A second matrix brings it to {last} numbers. About {_count(weights)} weights.",
        ]
    curve = [_short(apply(-4.0 + 8.0 * step / 16)) for step in range(17)]
    return {
        "lo": 1, "hi": 4, "at": 1, "st": 1, "ys": [first, hidden, hidden, last], "out": "width", "ax": "stage", "u": "", "ou": "",
        "op": {"k": "ffn", "w": [first, hidden, last], "two": gated, "act": name, "cv": curve, "say": say, "n": weights},
    }


def _generic() -> dict:
    """A feed-forward net whose kind and widths are not said: the shape every one has, not to scale."""
    say = [
        "In: a vector.",
        "A matrix takes it to a wider vector, often about four times as wide.",
        "An activation bends each of those numbers on its own. Which one is not said here.",
        "A second matrix brings it back to the width it came in with.",
    ]
    curve = [_short(_ACTS["silu"][1](-4.0 + 8.0 * step / 16)) for step in range(17)]
    return {
        "lo": 1, "hi": 4, "at": 1, "st": 1, "ys": [1, 4, 4, 1], "out": "width", "ax": "stage", "u": "", "ou": "",
        "op": {"k": "ffn", "w": [1, 4, 1], "lb": ["d", "wider", "d"], "two": False, "act": "activation", "cv": curve,
               "say": say, "n": 0},
    }


def _picture(op: Op, glyph: str) -> dict:
    if op.net:
        return _net(op)
    if op.kind in _ACTS:
        return _curve(op.kind)
    return _bars(op.kind, glyph)


def attach(rows: Sequence, found: list[dict], items: Sequence[str] = ()) -> None:
    """Give each operator's card its picture: the ones ``items`` declare, then the ones the formula names itself."""
    from eqlens.legend import _shape

    shapes = [_shape(row.key) for row in rows]
    done: set[int] = set()
    for op in parse(items):
        shape = _shape(op.key)
        index = next((i for i, other in enumerate(shapes) if other == shape), None)
        if index is None:
            raise FormulaError(f"--op {op.key}: that symbol has no row in the ledger")
        found[index].update(_picture(op, found[index]["g"]))
        done.add(index)
    for index, row in enumerate(rows):
        if index in done:
            continue
        if row.key.strip() == r"\odot":
            found[index].update(_product())
            continue
        name = word(row.key) or ""
        kind = NAMES.get(name, (None, None, None))[2]
        if name in ("FFN", "MLP"):
            found[index].update(_generic())
        elif kind:
            found[index].update(_picture(Op(row.key, kind), found[index]["g"]))


def refusal(key: str) -> str | None:
    """Why a bench cannot work out the layer ``key`` names. None when it names none."""
    name = word(key)
    if name not in NAMES or scalar(key):
        return None
    if NAMES[name][2] == "gelu":
        return f"{key} needs the error function, which a bench does not have"
    return (
        f"{key} is a layer of a network: it takes a whole vector and gives a whole vector, so there is no one number "
        "to plot. Its card in the html output shows what it does"
    )


def _silu(x: tuple) -> tuple:
    return ("div", x, ("add", ("num", 1.0), ("call", "exp", ("neg", x))))


def _relu(x: tuple) -> tuple:
    return ("div", ("add", x, ("call", "abs", x)), ("num", 2.0))


def scalar(key: str):
    """An activation that is plain arithmetic on one number, as a function from the bench's node for ``x`` to its node."""
    kind = NAMES.get(word(key) or "", (None, None, None))[2]
    return {"silu": _silu, "relu": _relu}.get(kind)


def applied(node: tuple) -> tuple[str, str, tuple] | None:
    """When ``node`` is an activation as ``scalar`` writes it: its kind, its name, and what is inside it."""
    if isinstance(node, tuple) and node[0] == "div":
        if node == _silu(node[1]):
            return "silu", _ACTS["silu"][0], node[1]
        if isinstance(node[1], tuple) and node[1][0] == "add" and node == _relu(node[1][1]):
            return "relu", _ACTS["relu"][0], node[1][1]
    return None


def hint(kind: str) -> str:
    """What an activation does, in plain words."""
    return _ACTS[kind][2]
