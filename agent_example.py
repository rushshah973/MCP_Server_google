import asyncio
import os
import sys
import logging
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("mcp_agent_example")

async def run_agent(recipient_email: str):
    logger.info("Starting AI Agent workflow connecting to local Google MCP Server...")
    
    # Define server parameters to launch the server as a subprocess.
    # Using sys.executable guarantees it uses the same python/venv.
    server_script = os.path.abspath("server.py")
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[server_script, "--transport", "stdio"],
        env=os.environ.copy()
    )
    
    logger.info(f"Connecting to MCP server at: {server_script}")
    
    # Connect to the server using the stdio transport client
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            # Initialize the connection
            await session.initialize()
            logger.info("MCP Session successfully initialized.")
            
            # Step 1: Read latest emails
            logger.info("Step 1: Fetching latest emails...")
            list_result = await session.call_tool("list_emails", arguments={"max_results": 5})
            
            # FastMCP tools return output as text content blocks
            content_list = list_result.content
            if not content_list:
                logger.warning("No emails retrieved or empty response.")
                return
                
            email_data_str = content_list[0].text
            print("\n--- Latest Emails ---")
            print(email_data_str)
            print("--------------------\n")
            
            # Synthesize a summary (in a real agent, this is passed to an LLM context)
            summary_content = (
                "AI Agent Summary of Recent Emails\n"
                "=================================\n\n"
                "Below is a structured summary of the latest emails in your inbox:\n\n"
                f"{email_data_str}\n\n"
                "Processed and generated automatically by Google MCP Server Agent."
            )
            
            # Step 2: Create a Google Doc with the summary
            logger.info("Step 2: Creating a Google Doc for the summary...")
            doc_title = "AI Agent Email Summary Report"
            doc_result = await session.call_tool("create_document", arguments={
                "title": doc_title,
                "content": summary_content
            })
            
            print("\n--- Google Doc Creation Result ---")
            print(doc_result.content[0].text)
            print("----------------------------------\n")
            
            # Step 3: Send the summary via Gmail
            logger.info(f"Step 3: Sending the summary email to {recipient_email}...")
            email_subject = "Automated AI Email Summary & Google Doc Report"
            email_body = (
                f"Hello,\n\n"
                f"The AI Agent has processed your recent inbox emails.\n"
                f"A document summary report has been compiled and saved to your Google Docs.\n\n"
                f"--- Compiled Summary ---\n"
                f"{summary_content}\n\n"
                f"Regards,\n"
                f"AI MCP Server Agent"
            )
            
            send_result = await session.call_tool("send_email", arguments={
                "to": recipient_email,
                "subject": email_subject,
                "body": email_body
            })
            
            print("\n--- Gmail Send Result ---")
            print(send_result.content[0].text)
            print("-------------------------\n")
            
            logger.info("AI Agent workflow completed successfully!")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python agent_example.py <recipient_email>")
        sys.exit(1)
        
    recipient = sys.argv[1]
    
    # Run the async agent loop
    try:
        asyncio.run(run_agent(recipient))
    except Exception as e:
        logger.error(f"Agent workflow failed: {e}")
        sys.exit(1)
