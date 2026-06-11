import argparse
import logging
from dotenv import load_dotenv
from fastmcp import FastMCP
from config import settings
from gmail_tools import register_gmail_tools
from docs_tools import register_docs_tools

# Load environment variables from .env if present
load_dotenv()

# Setup logging
logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger("google_mcp_server")

def create_server() -> FastMCP:
    """Create and configure the FastMCP server instance."""
    mcp = FastMCP(
        "Google MCP Server",
        description="Model Context Protocol Server for Gmail and Google Docs integrations."
    )
    
    # Register Gmail and Docs tools
    register_gmail_tools(mcp)
    register_docs_tools(mcp)
    
    return mcp

def main():
    parser = argparse.ArgumentParser(description="Start the Google MCP Server.")
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse"],
        default="stdio",
        help="Transport type to run the server on (default: stdio)."
    )
    parser.add_argument(
        "--host",
        default=settings.mcp_host,
        help=f"Host address to bind for network transports (default: {settings.mcp_host})."
    )
    parser.add_argument(
        "--port",
        type=int,
        default=settings.mcp_port,
        help=f"Port to bind for network transports (default: {settings.mcp_port})."
    )
    
    args = parser.parse_args()
    mcp = create_server()
    
    if args.transport == "stdio":
        logger.info("Starting Google MCP Server on stdio transport...")
        mcp.run(transport="stdio")
    elif args.transport == "sse":
        logger.info(f"Starting Google MCP Server on sse transport at http://{args.host}:{args.port}...")
        mcp.run(transport="sse", host=args.host, port=args.port)

if __name__ == "__main__":
    main()
