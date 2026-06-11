# Google MCP Server

A production-ready Model Context Protocol (MCP) server built in Python that exposes the Google Gmail and Google Docs APIs to AI agents (such as Claude Desktop, Cursor, and OpenAI Agents SDK).

## Tech Stack
*   **Python 3.11+**
*   **FastMCP** for streamlined Model Context Protocol setup
*   **Google OAuth 2.0 & Client Libraries** (`google-api-python-client`, `google-auth-oauthlib`)
*   **Pydantic** for configuration and output validation
*   **BeautifulSoup4** for parsing raw HTML emails to plain text

---

## Features & Exposed Tools

### Gmail Tools
1.  `list_emails(query: Optional[str], max_results: int)`: Lists recent emails (optimized metadata headers).
2.  `get_email(message_id: str)`: Fetches full text and HTML body of a specific message.
3.  `send_email(to: str, subject: str, body: str, html_body: Optional[str])`: Sends plain-text or HTML emails.
4.  `search_emails(gmail_query: str)`: Searches emails using standard Gmail search query syntax.
5.  `draft_email(to: str, subject: str, body: str)`: Creates a new email draft.

### Google Docs Tools
1.  `list_documents()`: Lists recent Google Documents (via the Google Drive API).
2.  `get_document(document_id: str)`: Retrieves the plain text contents of a document.
3.  `create_document(title: str, content: Optional[str])`: Creates a new Google Doc with optional initial text.
4.  `update_document(document_id: str, content: str)`: Safely overwrites the entire contents of a document.
5.  `append_document(document_id: str, content: str)`: Appends text to the end of a document.

---

## Installation & Setup

### 1. Clone & Install Dependencies
First, create a virtual environment and install the required Python packages:

```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Set Up Google Cloud & OAuth Credentials
To use Google APIs, you must create a project in the Google Cloud Console and obtain OAuth 2.0 Credentials:

1.  Go to the [Google Cloud Console](https://console.cloud.google.com/).
2.  Create a new project.
3.  **Enable the APIs:**
    *   Search for **Gmail API** and click **Enable**.
    *   Search for **Google Docs API** and click **Enable**.
    *   Search for **Google Drive API** (needed for listing documents) and click **Enable**.
4.  **Configure OAuth Consent Screen:**
    *   Navigate to **APIs & Services > OAuth consent screen**.
    *   Select User Type **External** (or Internal if using a Google Workspace account).
    *   Add your own email address as a **Test User** (since your app will be in "Testing" mode).
5.  **Create Credentials:**
    *   Navigate to **APIs & Services > Credentials**.
    *   Click **Create Credentials > OAuth client ID**.
    *   Select Application Type: **Desktop app**.
    *   Click **Create** and download the credentials JSON file.
6.  Rename the downloaded file to `credentials.json` and place it in the root directory of this project.

### 3. Configure Environment Variables
Create a `.env` file based on `.env.example`:

```bash
cp .env.example .env
```

Review the `.env` settings. By default, it looks for `credentials.json` in the root directory and writes the authorized tokens to `token.json`.

---

## Authentication Flow

Because MCP servers run headlessly as subprocesses within AI clients (which corrupts the `stdio` pipeline if terminal input is requested), you must authorize the server **before** launching it inside your AI clients.

Run the standalone auth script:

```bash
python auth.py
```

This will spin up a temporary local web server and open a browser window requesting authorization. Approve the requested scopes. Upon completion, a `token.json` file will be generated in your project root. The server will now run seamlessly and automatically refresh the access tokens behind the scenes.

---

## Running the Server Locally

### Standard Stdio Transport (Default)
Useful for local shell usage and CLI clients:
```bash
python server.py --transport stdio
```

### Server-Sent Events (SSE) Transport
Useful for remote deployments or connecting over HTTP:
```bash
python server.py --transport sse --host 127.0.0.1 --port 8000
```

---

## Integrations

### 1. Claude Desktop
Add the server configuration to your Claude Desktop configuration file.
*   **MacOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
*   **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`

Example configuration:
```json
{
  "mcpServers": {
    "google-mcp-server": {
      "command": "/Users/rushabh/NextLeap Projects /Google MCP Server/venv/bin/python",
      "args": [
        "/Users/rushabh/NextLeap Projects /Google MCP Server/server.py",
        "--transport",
        "stdio"
      ],
      "env": {
        "GOOGLE_CREDENTIALS_FILE": "/Users/rushabh/NextLeap Projects /Google MCP Server/credentials.json",
        "GOOGLE_TOKEN_FILE": "/Users/rushabh/NextLeap Projects /Google MCP Server/token.json"
      }
    }
  }
}
```
*(Replace paths with the absolute paths to your virtual environment's Python executable and project directory).*

### 2. Cursor
To connect this server to Cursor:
1.  Open Cursor Settings (`Cmd+,` or `Ctrl+,`).
2.  Navigate to **Features > MCP**.
3.  Click **+ Add New MCP Server**.
4.  Configure:
    *   **Name:** `google-mcp-server`
    *   **Type:** `command`
    *   **Command:** `/absolute/path/to/venv/bin/python /absolute/path/to/server.py --transport stdio`

### 3. OpenAI Agents SDK
To connect to an OpenAI Agent, use the SSE transport:
1.  Start the MCP server with SSE transport: `python server.py --transport sse --port 8000`
2.  In your agent definition, load tools from the server's SSE endpoint:
```python
from openai_agents import Agent, MCPToolProvider

agent = Agent(
    name="Google Workflow Agent",
    tool_providers=[
        MCPToolProvider(sse_url="http://127.0.0.1:8000/sse")
    ]
)
```

### 4. Any MCP-Compatible AI Agent (Python SDK client connection)
Use the included `agent_example.py` as a reference. You can test the end-to-end flow by executing:

```bash
python agent_example.py your-recipient-email@example.com
```

This script programmatically launches the server over `stdio`, retrieves the latest 5 emails, compiles a report summary, creates a new Google Doc, and sends the summary email to the address provided.
