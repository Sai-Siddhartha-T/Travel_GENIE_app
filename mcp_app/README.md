# Travel-Genie MCP App Companion

Standalone interactive MCP App built with `@modelcontextprotocol/ext-apps` and `mcp` 2.x (`MCPServer`), exposing `ui://travel-genie/companion.html` (`text/html;profile=mcp-app`) backed directly by Travel-Genie's canonical 50-destination registry and FastAPI server.

## Build the Single-File UI

```powershell
Set-Location d:\Travel-Genie\mcp_app\ui
npm install
npm run build
```

Outputs a single self-contained document to `d:\Travel-Genie\mcp_app\dist\companion.html` (`< 10 MiB`, strict CSP, host theme tokens).

## Run the MCP Server (stdio)

```powershell
Set-Location d:\Travel-Genie
.\backend\.venv\Scripts\python.exe mcp_app\server.py
```

## Optional Antigravity Plugin Packaging

To register it globally in Antigravity, place a folder under `~/.gemini/config/plugins/travel-genie-companion/` with:

- `plugin.json`: `{"name": "travel-genie-companion", "description": "Travel-Genie 50-destination explorer & multi-city leg companion"}`
- `mcp_config.json`:
  ```json
  {
    "mcpServers": {
      "companion": {
        "command": "d:/Travel-Genie/backend/.venv/Scripts/python.exe",
        "args": ["d:/Travel-Genie/mcp_app/server.py"]
      }
    }
  }
  ```

Nothing is written outside the repository automatically.
