"""Where each node goes and which community it joins: a seeded force layout and label propagation, pure Python."""
import math
import random
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from .graph import Graph, trim

SPACING = 60.0             # px a linked pair settles at, roughly
ITERATIONS = 160


@dataclass(frozen=True, slots=True)
class Drawing:
    graph: Graph                           # what gets drawn, already trimmed
    total: int                             # nodes before the cap
    pos: dict[str, tuple[float, float]]
    group: dict[str, int]                  # node id to community, 0 the biggest
    names: list[str]                       # community name by number


def neighbors(g: Graph) -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    for ed in g.edges:
        if ed.src != ed.dst:
            out[ed.src].add(ed.dst)
            out[ed.dst].add(ed.src)
    return out


def _forces(xs, ys, links, k):
    """Push every pair apart, pull linked pairs together, and draw everything gently to the centre."""
    n = len(xs)
    fx, fy = [0.0] * n, [0.0] * n
    kk = k * k
    for i in range(n):
        xi, yi = xs[i], ys[i]
        ax, ay = fx[i], fy[i]
        for j in range(i + 1, n):
            dx, dy = xi - xs[j], yi - ys[j]
            d2 = dx * dx + dy * dy
            push = kk / (d2 if d2 > 0.01 else 0.01)
            ax += dx * push
            ay += dy * push
            fx[j] -= dx * push
            fy[j] -= dy * push
        fx[i], fy[i] = ax, ay
    for a, b in links:
        dx, dy = xs[a] - xs[b], ys[a] - ys[b]
        pull = math.hypot(dx, dy) / k
        fx[a] -= dx * pull; fy[a] -= dy * pull
        fx[b] += dx * pull; fy[b] += dy * pull
    for i in range(n):
        fx[i] -= xs[i] * 0.05
        fy[i] -= ys[i] * 0.05
    return fx, fy


def layout(g: Graph, seed: int = 7) -> dict[str, tuple[float, float]]:
    """Fruchterman-Reingold with a fixed seed, so one search always draws the same picture."""
    ids = list(g.nodes)
    if len(ids) == 1:
        return {ids[0]: (0.0, 0.0)}
    rng = random.Random(seed)
    spread = SPACING * math.sqrt(len(ids))
    xs, ys = [], []
    for _ in ids:
        xs.append(rng.uniform(-spread, spread))
        ys.append(rng.uniform(-spread, spread))
    index = {nid: i for i, nid in enumerate(ids)}
    links = [(index[ed.src], index[ed.dst]) for ed in g.edges if ed.src != ed.dst]
    for step in range(ITERATIONS):
        heat = spread * (1 - step / ITERATIONS) / 4 + 1
        fx, fy = _forces(xs, ys, links, SPACING)
        for i in range(len(ids)):
            dx, dy = fx[i], fy[i]
            length = math.hypot(dx, dy) or 1.0
            move = min(length, heat) / length
            xs[i] += dx * move
            ys[i] += dy * move
    return {nid: (round(xs[i], 2), round(ys[i], 2)) for i, nid in enumerate(ids)}


ENDPOINTS = "endpoints"


def home(file: str, repos: list[str]) -> str:
    """Where a node lives: its repo when the root holds several, else its top folder; endpoints have no file."""
    if not file:
        return ENDPOINTS
    repo = next((r for r in repos if file.startswith(r.rstrip("/") + "/")), None)
    if repo:
        return repo.rsplit("/", 1)[-1]
    return file.split("/", 1)[0] if "/" in file else "(root)"


def communities(g: Graph, repos: list[str]) -> tuple[dict[str, int], list[str]]:
    """Node id to community number (0 the biggest) and the community names: one per repo or folder."""
    where = {nid: home(node.file, repos) for nid, node in g.nodes.items()}
    sizes = Counter(where.values())
    names = sorted(sizes, key=lambda name: (-sizes[name], name))
    number = {name: i for i, name in enumerate(names)}
    return {nid: number[name] for nid, name in where.items()}, names


def plan(g: Graph, limit: int, repos: Sequence[str] = ()) -> Drawing:
    """Everything the view needs, computed off the UI thread."""
    shown = trim(g, limit)
    group, names = communities(shown, list(repos))
    return Drawing(shown, len(g.nodes), layout(shown), group, names)
