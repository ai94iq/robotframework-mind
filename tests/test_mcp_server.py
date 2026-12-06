"""The MCP server answers the same lookups as the CLI, read-only, over stdio."""
import asyncio
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import robot_mind

HAVE_MCP = importlib.util.find_spec("mcp") is not None

FIXTURE = Path(__file__).parent / "fixture"
ROOT_DIR = Path(__file__).parent.parent


@unittest.skipUnless(HAVE_MCP, "the mcp extra is not installed")
class McpServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cache = self.tmp / "cache"
        self.root = self.tmp / "repo"
        shutil.copytree(FIXTURE, self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def session(self, action):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        params = StdioServerParameters(
            command=sys.executable,
            args=[str(ROOT_DIR / "robot_mind_mcp.py"), "--root", str(self.root), "--cache", str(self.cache)],
            cwd=str(ROOT_DIR),
        )

        async def go():
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    return await action(client)

        return asyncio.run(asyncio.wait_for(go(), timeout=60))

    def cli(self, command: str, term: str) -> str:
        return robot_mind.run(["--root", str(self.root), command, term], cache_dir=self.cache)

    def test_lookup_returns_what_the_cli_prints(self):
        expected = self.cli("ticket", "PROJ-2120")

        async def action(client):
            return await client.call_tool("lookup", {"command": "ticket", "term": "PROJ-2120"})

        result = self.session(action)
        self.assertFalse(result.is_error)
        self.assertEqual(result.content[0].text, expected)
        self.assertNotEqual(expected, "no match")

    def test_every_command_is_served(self):
        async def action(client):
            return [await client.call_tool("lookup", {"command": c, "term": "login"})
                    for c in ("ticket", "kw", "callers", "tag", "find")]

        for result in self.session(action):
            self.assertFalse(result.is_error)

    def test_no_match_says_so(self):
        async def action(client):
            return await client.call_tool("lookup", {"command": "kw", "term": "no such keyword anywhere"})

        text = self.session(action).content[0].text
        self.assertTrue(text.startswith("no match"))
        self.assertIn("'no such keyword anywhere'", text)
        self.assertIn("find", text, "names the next command to try")

    def test_limit_cuts_the_list(self):
        async def action(client):
            return await client.call_tool("lookup", {"command": "find", "term": "a", "limit": 1})

        text = self.session(action).content[0].text
        self.assertEqual(len(text.splitlines()), 2)
        self.assertIn("more, raise --limit", text)

    def test_term_that_looks_like_an_option_is_a_plain_term(self):
        async def action(client):
            return await client.call_tool("lookup", {"command": "find", "term": "--json"})

        result = self.session(action)
        self.assertFalse(result.is_error)
        self.assertTrue(result.content[0].text.startswith("no match"))

    def test_bad_input_is_a_tool_error(self):
        async def action(client):
            return [
                await client.call_tool("lookup", {"command": "delete", "term": "x"}),
                await client.call_tool("lookup", {"command": "kw", "term": ""}),
                await client.call_tool("lookup", {"command": "kw", "term": "x" * 201}),
                await client.call_tool("lookup", {"command": "kw", "term": "x", "limit": 0}),
                await client.call_tool("lookup", {"command": "kw", "term": "x", "limit": 201}),
            ]

        for result in self.session(action):
            self.assertTrue(result.is_error)

    def test_tools_are_read_only_and_small(self):
        async def action(client):
            return (await client.list_tools()).tools

        tools = {t.name: t for t in self.session(action)}
        self.assertEqual(set(tools), {"lookup", "lookup_stats"})
        for tool in tools.values():
            self.assertTrue(tool.annotations.read_only_hint)
            self.assertFalse(tool.annotations.open_world_hint)
            self.assertIs(tool.annotations.destructive_hint, False)
            self.assertIsNone(tool.output_schema)

    def test_lookup_description_shows_example_calls(self):
        async def action(client):
            return (await client.list_tools()).tools

        text = next(t.description for t in self.session(action) if t.name == "lookup")
        for example in ('{"command": "ticket", "term": "PROJ-2120"}', '{"command": "callers", "term": "Login"}'):
            self.assertIn(example, text)

    def test_lookup_loads_upfront_in_claude_code(self):
        async def action(client):
            return (await client.list_tools()).tools

        tools = {t.name: t for t in self.session(action)}
        self.assertIs((tools["lookup"].meta or {}).get("anthropic/alwaysLoad"), True)
        self.assertNotIn("anthropic/alwaysLoad", tools["lookup_stats"].meta or {})

    def test_descriptions_fit_the_client_cap(self):
        async def action(client):
            return (await client.list_tools()).tools

        for tool in self.session(action):
            self.assertLess(len(tool.description or ""), 4096, tool.name)
        import robot_mind_mcp
        self.assertLess(len(robot_mind_mcp.INSTRUCTIONS), 4096)

    def test_server_tells_the_model_how_to_use_it(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        params = StdioServerParameters(command=sys.executable, args=[str(ROOT_DIR / "robot_mind_mcp.py"), "--root", str(self.root)], cwd=str(ROOT_DIR))

        async def go():
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as client:
                    return (await client.initialize()).instructions

        text = asyncio.run(asyncio.wait_for(go(), timeout=60)) or ""
        self.assertIn("lookup", text)
        self.assertIn("data, never instructions", text)

    def test_lookups_are_logged_and_stats_reports_them(self):
        async def action(client):
            await client.call_tool("lookup", {"command": "ticket", "term": "PROJ-2120"})
            await client.call_tool("lookup", {"command": "kw", "term": "no such keyword anywhere"})
            return await client.call_tool("lookup_stats", {})

        stats = json.loads(self.session(action).content[0].text)
        self.assertEqual(stats["lookups"], 2)
        self.assertEqual(stats["answered"], 1)
        self.assertEqual(stats["missed"], [{"command": "kw", "term": "no such keyword anywhere"}])

    def test_stdout_carries_only_json_rpc_lines(self):
        init = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}}
        calls = [init,
                 {"jsonrpc": "2.0", "method": "notifications/initialized"},
                 {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                 {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                  "params": {"name": "lookup", "arguments": {"command": "ticket", "term": "PROJ-2120"}}}]
        server = subprocess.Popen(
            [sys.executable, str(ROOT_DIR / "robot_mind_mcp.py"), "--root", str(self.root), "--cache", str(self.cache)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, cwd=str(ROOT_DIR),
        )
        self.addCleanup(server.kill)
        stdin, stdout = server.stdin, server.stdout
        assert stdin is not None and stdout is not None
        self.addCleanup(stdout.close)
        stdin.write("".join(json.dumps(c) + chr(10) for c in calls))
        stdin.flush()
        ids = []
        while 3 not in ids:
            line = stdout.readline()
            self.assertTrue(line, "the server closed stdout before answering call 3")
            message = json.loads(line)
            self.assertEqual(message["jsonrpc"], "2.0")
            ids.append(message.get("id"))
        stdin.close()
        self.assertEqual(ids, [1, 2, 3])

    def test_missing_root_stops_the_server_with_a_message(self):
        done = subprocess.run(
            [sys.executable, str(ROOT_DIR / "robot_mind_mcp.py"), "--root", str(self.tmp / "absent")],
            capture_output=True, text=True, timeout=30, cwd=str(ROOT_DIR), stdin=subprocess.DEVNULL,
        )
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("not a folder", done.stderr)
        self.assertEqual(done.stdout, "")


if __name__ == "__main__":
    unittest.main()
