import asyncio
import os
import sys
from dotenv import load_dotenv

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError:
    print("WARNING: 'mcp' client SDK not found. The 'mcp' SDK requires Python >= 3.10.")
    print("Once you upgrade your Python version to 3.10+, you can run this script to test end-to-end.")
    sys.exit(0)

# Load environment variables from .env
load_dotenv()

async def main():
    server_script = os.path.abspath("server.py")
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[server_script, "--transport", "stdio"],
        env=os.environ.copy()
    )
    
    print("Launching MCP server subprocess...")
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print("Session initialized successfully.")
            
            # Create a test document with complex markdown
            doc_title = "Formatted Markdown Test Doc"
            doc_content = (
                "# Formatted Markdown Test\n\n"
                "This document was created by the **Google Docs MCP Server** formatting test.\n\n"
                "## Features Supported:\n"
                "* **Bold** text style\n"
                "* *Italic* text style\n"
                "* ***Bold and Italic*** nested style\n"
                "  * Indented sub-bullets (nesting level 1)\n"
                "    * Deeper sub-bullets (nesting level 2)\n\n"
                "## Numbered Lists:\n"
                "1. First item\n"
                "2. Second item\n\n"
                "Enjoy formatting in Google Docs!"
            )
            print("Calling create_document tool...")
            res = await session.call_tool("create_document", arguments={
                "title": doc_title,
                "content": doc_content,
                "parse_markdown": True
            })
            print("\nResult:")
            print(res.content[0].text)

if __name__ == "__main__":
    asyncio.run(main())
