"""
Interactive Chat Bot with Cisco MCP Server.

This example demonstrates an interactive chat interface with conversation memory,
allowing users to have continuous conversations with the AI agent about Cisco products,
bugs, security vulnerabilities, and support cases.

Features:
- Conversation memory to maintain context across queries
- Interactive command-line interface
- Support for all Cisco Support APIs
- Exit commands: 'exit', 'quit', or 'bye'

Usage:
    python examples/interactive_chat.py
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
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.chat_history import BaseChatMessageHistory, InMemoryChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

# Import helper functions from main.py
from main import create_langchain_tools_from_mcp

# Load environment variables
load_dotenv()

# Store for conversation histories
store: Dict[str, BaseChatMessageHistory] = {}


def get_session_history(session_id: str) -> BaseChatMessageHistory:
    """Get or create a chat history for a session."""
    if session_id not in store:
        store[session_id] = InMemoryChatMessageHistory()
    return store[session_id]


def print_banner():
    """Print welcome banner."""
    print("\n" + "="*70)
    print(" 🤖 Cisco Support AI Assistant - Interactive Chat")
    print("="*70)
    print("\nAsk me anything about Cisco products, bugs, security, or support!")
    print("\nAvailable commands:")
    print("  - Type your question and press Enter")
    print("  - Type 'exit', 'quit', or 'bye' to end the session")
    print("  - Type 'clear' to clear conversation history")
    print("  - Type 'help' to see example queries")
    print("\n" + "="*70 + "\n")


def print_help():
    """Print example queries."""
    print("\n📚 Example Queries:")
    print("  • 'Search for recent bugs related to crash in Cisco products'")
    print("  • 'Find high-severity bugs modified in the last 30 days'")
    print("  • 'What security vulnerabilities affect IOS-XE?'")
    print("  • 'Show me end-of-life information for Catalyst 9200'")
    print("  • 'Search for bugs affecting ASR 1000 series'")
    print("  • 'What are the latest PSIRT advisories?'")
    print()


async def main():
    """Main interactive chat loop."""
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
                    default_headers={
                        "HTTP-Referer": "http://localhost:3000",
                        "X-Title": "LangChain Cisco MCP Interactive Chat",
                    }
                )

                # Create prompt template with memory placeholder
                prompt = ChatPromptTemplate.from_messages([
                    ("system", """You are a helpful Cisco Support AI assistant with access to Cisco's support APIs.

You can help users with:
- Searching for bugs and product issues
- Finding security vulnerabilities (PSIRT advisories)
- Checking end-of-life (EoX) information
- Managing support cases
- Getting product information
- Software recommendations

Always be helpful, accurate, and concise in your responses. When using tools, explain what you're doing.
If you don't find information, suggest alternative searches or provide helpful guidance."""),
                    MessagesPlaceholder(variable_name="chat_history"),
                    ("human", "{input}"),
                    MessagesPlaceholder(variable_name="agent_scratchpad"),
                ])

                # Create agent with tools and memory
                agent = create_tool_calling_agent(model, cisco_tools, prompt)
                agent_executor = AgentExecutor(
                    agent=agent,
                    tools=cisco_tools,
                    verbose=True,
                    handle_parsing_errors=True,
                )

                # Wrap with message history
                agent_with_chat_history = RunnableWithMessageHistory(
                    agent_executor,
                    get_session_history,
                    input_messages_key="input",
                    history_messages_key="chat_history",
                )

                # Session ID for this conversation
                session_id = "cisco_chat_session"

                # Print banner
                print_banner()

                # Interactive chat loop
                while True:
                    try:
                        # Get user input
                        user_input = input("You: ").strip()

                        # Handle empty input
                        if not user_input:
                            continue

                        # Handle exit commands
                        if user_input.lower() in ["exit", "quit", "bye"]:
                            print("\n👋 Thanks for using Cisco Support AI Assistant. Goodbye!\n")
                            break

                        # Handle clear command
                        if user_input.lower() == "clear":
                            if session_id in store:
                                store[session_id].clear()
                            print("\n🗑️  Conversation history cleared.\n")
                            continue

                        # Handle help command
                        if user_input.lower() == "help":
                            print_help()
                            continue

                        # Process query with agent
                        print("\n🤔 Thinking...\n")

                        response = await agent_with_chat_history.ainvoke(
                            {"input": user_input},
                            config={"configurable": {"session_id": session_id}}
                        )

                        # Print response
                        print("\n" + "─"*70)
                        print(f"🤖 Assistant: {response['output']}")
                        print("─"*70 + "\n")

                    except KeyboardInterrupt:
                        print("\n\n👋 Thanks for using Cisco Support AI Assistant. Goodbye!\n")
                        break
                    except Exception as e:
                        print(f"\n❌ Error: {str(e)}\n")
                        print("Please try again or type 'exit' to quit.\n")

    except KeyboardInterrupt:
        print("\n\n👋 Shutting down gracefully...\n")
    except Exception as e:
        print(f"\n❌ Fatal Error: {e}\n")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
