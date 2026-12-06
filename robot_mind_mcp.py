"""Read-only MCP server over robot_mind: lookups in one Robot Framework repo, served over stdio.

Usage: python robot_mind_mcp.py [--root REPO] [--cache DIR]
"""
import argparse
import sys
from pathlib import Path
from typing import Annotated, Literal

from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

import robot_mind

READ_ONLY = ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False)
TERM_MAX = 200
LIMIT_MAX = 200

Command = Literal["ticket", "kw", "callers", "tag", "find"]
Term = Annotated[str, Field(min_length=1, max_length=TERM_MAX)]
Limit = Annotated[int, Field(ge=1, le=LIMIT_MAX)]


def build_server(root: Path, cache_dir: Path | None = None) -> MCPServer:
    """A server bound to one repo; callers choose a command and a term, never a path."""
    server = MCPServer("robotframework-mind")

    @server.tool(annotations=READ_ONLY, structured_output=False)
    def lookup(command: Command, term: Term, limit: Limit = 20) -> str:
        """Exact lookup in the Robot Framework repo. ticket: tests, files and docs naming a Jira key. kw: a keyword's definition. callers: where a keyword is called. tag: tests with a tag. find: free-text name search. Output: kind, name, file:line."""
        return robot_mind.render(robot_mind.logged_query(root, command, term, cache_dir), limit)

    @server.tool(annotations=READ_ONLY, structured_output=False)
    def lookup_stats() -> str:
        """How many lookups were made, the share that found something, and the terms that found nothing."""
        return robot_mind.lookup_stats(cache_dir or robot_mind.default_cache())

    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="robot_mind_mcp", description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--cache", type=Path, default=None)
    args = parser.parse_args(argv)
    if not args.root.is_dir():
        sys.exit(f"robot_mind_mcp: {args.root} is not a folder")
    build_server(args.root, args.cache).run()


if __name__ == "__main__":
    main()
