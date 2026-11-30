import asyncio
from mcp import Client
from pprint import pprint
import json

async def main():
    async with Client("https://mcp.pendleren.dk/") as client:

        result = await client.call_tool(
            "search_departures",
            {
                "from_station": "Odense St.",
                "to_station": "København H",
                "date": "2026-11-23",
                "from_time": "11:57"
            }
        )
        
        if result.is_error:
            raise RuntimeError(f"Error calling tool: {result.content}")
        
        # Prefer the structured data, if available, otherwise fall back to the raw text output
        if result.structured_content is not None:
            data = result.structured_content
        else:
            data = json.loads(result.content[0].text)

        
        pprint(data.get("departures", [{}])[0])  # Print the first departure in a pretty format


if __name__ == "__main__":
    asyncio.run(main())