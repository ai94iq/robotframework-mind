# AGENTS.md

## What this is

robotframework-mind: exact lookups over a Robot Framework test repo. One index, three front ends: a CLI (`robot_mind.py`), a PySide6 desktop app (`robot_mind_app/`) and a read-only MCP server over stdio (`robot_mind_mcp.py`). Python 3.10 or newer; the only core dependency is `robotframework>=7`. Extras: `gui` (PySide6), `mcp` (mcp 2.x), `dev` (pytest).

## Layout

- `robot_mind.py`: index, queries, lookup log, CLI.
- `robot_mind_mcp.py`: MCP server; tools `lookup` and `lookup_stats`.
- `robot_mind_app/`: desktop app (window, graph, editors, worker).
- `tests/`: unittest and pytest tests; `tests/fixture/` is a small Robot repo the tests index.
- `packaging/`: PyInstaller bundles and the Windows installer; `docs/`: the project site.
- `.claude/settings.json`: allow, ask and deny rules for agents.
- `server.json`: MCP Registry manifest; `pyproject.toml`: package and entry points.

## Build, test, lint

Run from the repo root.

- Install: `python -m pip install -e ".[dev,gui,mcp]"`
- Test: `QT_QPA_PLATFORM=offscreen python -m pytest -q` (or `python -m unittest discover -s tests -t .`)
- Lint: `pyright` (must report 0 errors; pass `--pythonpath <venv python>` when the editor has no venv)
- Package: `python -m build && python -m twine check dist/*`
- Desktop bundle: `python packaging/build_bundle.py bundles`
- MCP smoke: `npx --no-install inspector --cli --method tools/list python robot_mind_mcp.py --root tests/fixture`

Leave `ROBOT_MIND_NO_LOG` unset when running `tests/test_lookup_log.py`; set it to 1 for ad hoc lookups.

## Release

1. Set `__version__` in `robot_mind_app/__init__.py`; set `version`, `packages[0].version` and the `==` pin in `server.json` to the same value (`tests/test_registry_files.py` enforces it).
2. Run the full test suite and pyright.
3. Commit, then push only with the owner's yes.
4. Create a GitHub release `vX.Y.Z` (tag equal to `__version__`). CI runs on release only: tests on three systems, bundles, installer, PyPI trusted publishing.
5. After the version is on PyPI: `mcp-publisher login github`, `mcp-publisher publish`, `mcp-publisher logout`.

## Hard rules

- No comments in code; docstrings only, with no dates or history.
- Plain ASCII in code, docs and commit messages.
- Clean-code rules apply; pyright must report 0 errors on every Python change.
- Write the failing test first, then the fix.
- Never push, tag or release without the owner's yes; name the repo, branch and the exact commits first.
- No secrets, tokens or machine paths in the repo.
- Commit messages: `type: short subject` (feat, fix, test, chore, docs); no Claude-Session or Co-Authored-By line.
