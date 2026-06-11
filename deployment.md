# Deploying Google MCP Server to Render

This guide explains how to deploy this Model Context Protocol (MCP) server to Render as an SSE (Server-Sent Events) Web Service.

---

## 1. Prerequisites

Before deploying, ensure you have:
* Created your Google Cloud project and configured OAuth credentials.
* Run the local authentication script to generate your user credentials:
  ```bash
  python auth.py
  ```
  This will create two essential files in your local project root:
  1. `credentials.json` (Google OAuth Client secrets)
  2. `token.json` (Authorized user OAuth tokens)

---

## 2. Deploying via Render Blueprint (Recommended)

This repository includes a `render.yaml` blueprint file that makes deployment simple.

1. Commit your codebase changes and push to GitHub. (Note: `credentials.json`, `token.json`, and `.env` are automatically ignored by Git and will not be pushed).
2. Go to the [Render Dashboard](https://dashboard.render.com/).
3. Click **New** > **Blueprint**.
4. Connect your GitHub repository. Render will automatically parse the `render.yaml` configuration.
5. In the Render UI, you will be prompted to provide values for the following environment variables:
   * **`GOOGLE_CREDENTIALS_JSON`**: Paste the complete JSON contents of your local `credentials.json` file.
   * **`GOOGLE_TOKEN_JSON`**: Paste the complete JSON contents of your local `token.json` file.
6. Click **Deploy**. Render will automatically build the environment using Python 3.11, install all requirements, and launch the SSE service.

---

## 3. Manual Deployment Setup

If you prefer to configure the Web Service manually:

1. Click **New** > **Web Service** on Render.
2. Select your connected GitHub repository.
3. Configure the following service settings:
   * **Language**: `Python`
   * **Build Command**: `pip install -r requirements.txt`
   * **Start Command**: `python server.py --transport sse --host 0.0.0.0 --port $PORT`
4. Under **Advanced Settings**, add the following Environment Variables:
   * **`PYTHON_VERSION`**: `3.11.0` (or `3.12.0`)
   * **`GOOGLE_CREDENTIALS_JSON`**: Paste the contents of your local `credentials.json`.
   * **`GOOGLE_TOKEN_JSON`**: Paste the contents of your local `token.json`.
5. Click **Create Web Service**.

---

## 4. Connecting the SSE Service to Clients

Once your Web Service is deployed and active:
* Render will assign a public URL (e.g. `https://google-mcp-server-xxxx.onrender.com`).
* Your SSE endpoint will be available at: `https://google-mcp-server-xxxx.onrender.com/sse`
* The tools description endpoint will be available at: `https://google-mcp-server-xxxx.onrender.com/tools`

You can connect this service to clients supporting SSE transports, such as the OpenAI Agents SDK:

```python
from openai_agents import Agent, MCPToolProvider

agent = Agent(
    name="Google Workflow Agent",
    tool_providers=[
        MCPToolProvider(sse_url="https://google-mcp-server-xxxx.onrender.com/sse")
    ]
)
```
