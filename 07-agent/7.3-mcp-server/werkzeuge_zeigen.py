"""Neu in 7.3: die Werkzeugliste, wie jedes Programm sie vom Server bekommt."""
import asyncio
import json

from mcp import Client, StdioServerParameters

from agent import HIER, umgebung


async def main():
    # Der Server startet wie beim Agenten. Die Person steht im Start, nicht in der Liste.
    server = StdioServerParameters(command="uv",
                                   args=["run", "server.py", "--person", "alex"],
                                   cwd=HIER, env=umgebung())
    async with Client(server) as client:
        liste = await client.list_tools()
    for werkzeug in liste.tools:
        eintrag = {"name": werkzeug.name, "description": werkzeug.description,
                   "input_schema": werkzeug.input_schema}
        print(json.dumps(eintrag, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
