# MCP server — connect this tool to Claude / Cursor / ChatGPT

This package ships an [MCP](https://modelcontextprotocol.io) (Model
Context Protocol) server so any MCP-aware LLM client can query the
ASSLSB energy-density model in natural language. The server runs as a
**local stdio subprocess** on your machine — no hosted endpoint, no
account required, no telemetry.

> Ask Claude: *"What's the cell-level Wh/kg at 50 μm separator, 45 %
> sulfur, 20 mg cm⁻² loading? And what would I need to change to hit
> 600 Wh/kg?"* — Claude calls `compute_energy_density` and
> `find_configurations_for_target` directly, returns exact numbers, no
> hallucinated math.

---

## Install

```bash
pip install asslsb-energy[mcp]
```

The `[mcp]` extra pulls in the `mcp` Python SDK on top of the base
package. Verify the server's console-script entry point installed:

```bash
which asslsb-energy-mcp
# /usr/local/bin/asslsb-energy-mcp  (or wherever your pip puts scripts)
```

---

## Configure your LLM client

### Claude Desktop

Edit (creating if absent) the file:

- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **Linux:** `~/.config/Claude/claude_desktop_config.json`

Add the `asslsb-energy` entry under `mcpServers`:

```json
{
  "mcpServers": {
    "asslsb-energy": {
      "command": "asslsb-energy-mcp"
    }
  }
}
```

If `asslsb-energy-mcp` isn't on Claude Desktop's PATH (Claude Desktop
runs in a sandboxed environment that may not see your shell's PATH),
use the absolute path returned by `which asslsb-energy-mcp`:

```json
{
  "mcpServers": {
    "asslsb-energy": {
      "command": "/usr/local/bin/asslsb-energy-mcp"
    }
  }
}
```

Restart Claude Desktop. You should see the asslsb-energy tool icon in
the conversation toolbar.

### Cursor / Zed / Cline / Continue

These use the same `mcpServers` config schema. Drop the same JSON block
into the editor's MCP settings (consult their docs for the exact file
location).

### ChatGPT

ChatGPT's MCP support is rolling out via ChatGPT Apps and ChatGPT
Agent. Once available in your tier, point it at the same
`asslsb-energy-mcp` command — the server is client-agnostic.

---

## Available tools

| Tool | What it does |
|---|---|
| `compute_energy_density` | Wh/kg + Wh/L + mass / volume breakdown at one operating point. All 14 cell-config knobs are kwargs with sensible defaults. |
| `find_configurations_for_target` | Inverse design: 3-D grid sweep over (thickness, sulfur ratio, loading) returning operating points within ±X % of a target Wh/kg. |
| `describe_cellconfig` | The resolved CellConfig as JSON — useful for "what assumptions does this projection make?". |
| `list_electrolyte_library` | The 11-material bundled SE library (sulfides, halides, oxide, polymer) with densities, conductivities, and stability windows. |

The LLM picks tools based on docstrings and JSON-schema descriptions
generated automatically from the Python type hints. Every numerical
input has a unit-bearing description and a realistic range bracket.

---

## Privacy

**Local stdio mode (default and only mode):**

- The MCP server is launched by your LLM client as a **subprocess on
  your own machine**.
- All Python computation runs locally. No network calls. No
  telemetry. No analytics.
- Your prompts, configurations, and computed results never reach any
  server we operate, because we do not operate one.
- The package contains zero phone-home code; you can confirm by
  searching `pip show asslsb-energy` for any analytics dependency
  (there are none).

**What's still governed by other parties:**

- Your LLM provider's privacy policy (Anthropic, OpenAI, etc.) covers
  the chat content sent to the model itself. The model decides when
  to call our tool; the tool runs locally; only the structured
  tool-call result returns to the model. Nothing about *our* code is
  in that loop.
- If you separately use the [Streamlit web app](https://solid-lithium-sulfur-energydensity.streamlit.app),
  Streamlit Community Cloud's policy governs its access logs.

We have no inbox, no opt-in, and no opt-out for our own data
collection because there is nothing to collect.

---

## Troubleshooting

**The tool icon doesn't appear in Claude Desktop.**

- Confirm `asslsb-energy-mcp` runs on your PATH from a fresh terminal.
- Use an absolute path in `claude_desktop_config.json` (not just the
  command name) — Claude Desktop's PATH may differ from your shell's.
- Check Claude Desktop's logs: View → Toggle Developer Tools → Console.
- Restart Claude Desktop fully (not just close-and-reopen window).

**"This tool is not available" or schema errors.**

- Ensure you installed with the `[mcp]` extra:
  `pip install --upgrade asslsb-energy[mcp]`.
- Check `python -c "from asslsb_energy import mcp_server; print(list(mcp_server.mcp._tool_manager._tools))"`
  — should list four tool names.

**The LLM is making up numbers.**

- Ask explicitly: *"Use the asslsb-energy tool. Don't estimate."*
- The tool will refuse unphysical inputs with a structured ValueError;
  the LLM should explain that error rather than work around it. If it
  doesn't, file an issue with the conversation transcript.
