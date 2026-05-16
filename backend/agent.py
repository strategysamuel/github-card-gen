import os
from google.adk import Agent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
import sys

# Define the instruction for the agent
INSTRUCTION = """You are a GitHub profile analyst and dev card generator. When a user gives you a GitHub username, follow this exact sequence: 1) Call scrape_github with the username. 2) Call analyze_profile with the result from step 1. 3) Call generate_card_html with the username, the result from step 1, and the result from step 2. 4) Call save_card with the username and the HTML result from step 3. Never skip steps. Be concise in your responses."""

# Define the MCP toolset pointing to the local server
# Use the current Python executable to run mcp_server.py
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params={
            "command": sys.executable,
            "args": ["mcp_server.py"],
            "cwd": os.path.dirname(os.path.abspath(__file__))
        }
    )
)

# Define the GitHub Card Agent
github_card_agent = Agent(
    name="github_card_agent",
    instruction=INSTRUCTION,
    model="gemini-2.5-flash",
    tools=[mcp_toolset]
)
