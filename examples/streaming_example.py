"""
Streaming Responses Example with Cisco MCP Server.

This example demonstrates real-time streaming of AI agent responses,
providing a better user experience for long-running queries by showing
output as it's generated rather than waiting for completion.

Features:
- Token-by-token streaming for immediate feedback
- Real-time tool call visibility
- Better UX for complex queries
- Support for multiple streaming queries

Usage:
    python examples/streaming_example.py
"""

import os
import sys
import asyncio
from typing import Any, Dict, List
from dotenv import load_dotenv

# Add parent directory to path to import from main.py
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

# Import helper functions from main.py
from main import create_langchain_tools_from_mcp

# Load environment variables
load_dotenv()


def print_banner():
    """Print welcome banner."""
    print("\n" + "="*70)
    print(" 🌊 Streaming Response Example - Cisco Support AI")
    print("="*70)
    print("\nThis example demonstrates real-time streaming of agent responses.")
    print("Watch as the AI thinks and responds in real-time!\n")
    print("="*70 + "\n")


async def stream_agent_response(agent_executor: AgentExecutor, query: str):
    """
    Stream an agent's response token by token.

    Args:
        agent_executor: The LangChain agent executor
        query: The user query to process
    """
    print(f"\n📝 Query: {query}\n")
    print("🤖 Assistant: ", end="", flush=True)

    full_response = ""

    try:
        # Stream events from the agent
        async for event in agent_executor.astream_events(
            {"input": query},
            version="v2",
        ):
            kind = event["event"]

            # Handle different event types
            if kind == "on_chat_model_stream":
                # Stream token-by-token output from the LLM
                content = event["data"]["chunk"].content
                if content:
                    print(content, end="", flush=True)
                    full_response += content

            elif kind == "on_tool_start":
                # Show when a tool is being called
                tool_name = event["name"]
                print(f"\n\n🔧 [Using tool: {tool_name}]", flush=True)

            elif kind == "on_tool_end":
                # Show when a tool completes
                print(f" ✓", flush=True)

        print("\n")
        return full_response

    except Exception as e:
        print(f"\n\n❌ Error during streaming: {str(e)}\n")
        return None


async def main():
    """Main execution function with streaming examples."""
    try:
        # Get MCP server URL from environment variable or use default
        mcp_server_url = os.getenv("MCP_SERVER_URL", "http://localhost:3000/mcp")
        mcp_auth_token = os.getenv("MCP_AUTH_TOKEN", "")

        print(f"🔌 Connecting to MCP server at {mcp_server_url}...")

        # Create headers with authentication if token provided
        headers = {}
        if mcp_auth_token:
            headers["Authorization"] = f"Bearer {mcp_auth_token}"

        # Initialize MCP client via HTTP
        async with streamablehttp_client(mcp_server_url, headers=headers) as (read, write, get_session_id):
            async with ClientSession(read, write) as session:
                await session.initialize()

                # Convert MCP tools to LangChain tools
                cisco_tools = await create_langchain_tools_from_mcp(session)
                print(f"✅ Loaded {len(cisco_tools)} Cisco Support tools\n")

                # Create the OpenAI model configured for OpenRouter
                model = ChatOpenAI(
                    model="anthropic/claude-3.5-sonnet",
                    api_key=os.getenv("OPENROUTER_API_KEY"),
                    base_url="https://openrouter.ai/api/v1",
                    streaming=True,  # Enable streaming
                    default_headers={
                        "HTTP-Referer": "http://localhost:3000",
                        "X-Title": "LangChain Cisco MCP Streaming",
                    }
                )

                # Create prompt template
                prompt = ChatPromptTemplate.from_messages([
                    ("system", """You are a helpful Cisco Support AI assistant with access to Cisco's support APIs.

Provide clear, concise, and accurate information about Cisco products, bugs, security vulnerabilities,
and support cases. When using tools, briefly explain what you're searching for."""),
                    ("human", "{input}"),
                    MessagesPlaceholder(variable_name="agent_scratchpad"),
                ])

                # Create agent with tools
                agent = create_tool_calling_agent(model, cisco_tools, prompt)
                agent_executor = AgentExecutor(
                    agent=agent,
                    tools=cisco_tools,
                    verbose=False,  # Disable verbose to avoid duplicate output
                    handle_parsing_errors=True,
                )

                # Print banner
                print_banner()

                # Example streaming queries
                queries = [
                    "Search for recent critical bugs in Cisco IOS-XE",
                    "Find security vulnerabilities affecting Catalyst 9000 series switches",
                    "What are the latest high-severity PSIRT advisories from the last 60 days?",
                ]

                # Process each query with streaming
                for i, query in enumerate(queries, 1):
                    print(f"\n{'─'*70}")
                    print(f"Example {i} of {len(queries)}")
                    print(f"{'─'*70}")

                    response = await stream_agent_response(agent_executor, query)

                    if i < len(queries):
                        print("\n⏳ Waiting 2 seconds before next query...")
                        await asyncio.sleep(2)

                print("\n" + "="*70)
                print(" ✅ All streaming examples completed!")
                print("="*70 + "\n")

    except KeyboardInterrupt:
        print("\n\n👋 Shutting down gracefully...\n")
    except Exception as e:
        print(f"\n❌ Fatal Error: {e}\n")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
