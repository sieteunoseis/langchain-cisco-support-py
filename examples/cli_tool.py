#!/usr/bin/env python3
"""
Simple CLI Tool for Cisco MCP Server Queries.

This example provides a command-line interface for quick Cisco Support queries
without needing to write custom code. Perfect for scripting and automation.

Features:
- Accept queries as command-line arguments
- Multiple output formats (text, JSON, markdown)
- Configurable verbosity levels
- Support for batch queries from files
- Exit codes for scripting

Usage:
    # Single query
    python examples/cli_tool.py "Find critical bugs in IOS-XE"

    # With options
    python examples/cli_tool.py --format json --verbose "Search for PSIRT advisories"

    # Batch from file
    python examples/cli_tool.py --batch queries.txt

    # Show help
    python examples/cli_tool.py --help
"""

import os
import sys
import asyncio
import argparse
import json
from typing import Any, Dict, List, Optional
from datetime import datetime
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


class OutputFormatter:
    """Handle different output formats."""

    @staticmethod
    def format_text(query: str, response: str, verbose: bool = False) -> str:
        """Format output as plain text."""
        if verbose:
            return f"""
{'='*70}
Query: {query}
{'='*70}
{response}
{'='*70}
"""
        return response

    @staticmethod
    def format_json(query: str, response: str, verbose: bool = False) -> str:
        """Format output as JSON."""
        output = {
            "timestamp": datetime.now().isoformat(),
            "query": query,
            "response": response
        }
        if verbose:
            output["format"] = "json"
            output["success"] = True
        return json.dumps(output, indent=2)

    @staticmethod
    def format_markdown(query: str, response: str, verbose: bool = False) -> str:
        """Format output as Markdown."""
        if verbose:
            return f"""# Cisco Support Query

**Query:** {query}

**Timestamp:** {datetime.now().isoformat()}

## Response

{response}

---
"""
        return f"**Query:** {query}\n\n{response}"


async def execute_query(
    agent_executor: AgentExecutor,
    query: str,
    output_format: str = "text",
    verbose: bool = False
) -> tuple[str, bool]:
    """
    Execute a single query and return formatted output.

    Args:
        agent_executor: The LangChain agent executor
        query: The user query
        output_format: Output format (text, json, markdown)
        verbose: Enable verbose output

    Returns:
        Tuple of (formatted_output, success)
    """
    try:
        if verbose:
            print(f"🔄 Processing query: {query}", file=sys.stderr)

        result = await agent_executor.ainvoke({"input": query})
        response = result.get("output", "No response")

        formatter = OutputFormatter()
        if output_format == "json":
            output = formatter.format_json(query, response, verbose)
        elif output_format == "markdown":
            output = formatter.format_markdown(query, response, verbose)
        else:
            output = formatter.format_text(query, response, verbose)

        return output, True

    except Exception as e:
        error_msg = f"Error: {str(e)}"
        if output_format == "json":
            error_output = json.dumps({
                "timestamp": datetime.now().isoformat(),
                "query": query,
                "error": str(e),
                "success": False
            }, indent=2)
            return error_output, False
        return error_msg, False


async def execute_batch(
    agent_executor: AgentExecutor,
    queries: List[str],
    output_format: str = "text",
    verbose: bool = False
) -> tuple[List[str], int]:
    """
    Execute multiple queries from a batch.

    Args:
        agent_executor: The LangChain agent executor
        queries: List of queries to execute
        output_format: Output format (text, json, markdown)
        verbose: Enable verbose output

    Returns:
        Tuple of (list of outputs, number of successful queries)
    """
    outputs = []
    successes = 0

    for i, query in enumerate(queries, 1):
        if verbose:
            print(f"\n🔄 [{i}/{len(queries)}] Processing...", file=sys.stderr)

        output, success = await execute_query(agent_executor, query, output_format, verbose)
        outputs.append(output)

        if success:
            successes += 1

        if i < len(queries) and verbose:
            print(f"⏳ Waiting before next query...", file=sys.stderr)
            await asyncio.sleep(1)

    return outputs, successes


async def main():
    """Main CLI execution function."""
    parser = argparse.ArgumentParser(
        description="Cisco Support AI CLI - Query Cisco APIs from the command line",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s "Find critical bugs in IOS-XE"
  %(prog)s --format json "Search for PSIRT advisories"
  %(prog)s --batch queries.txt --format markdown
  %(prog)s --verbose "What bugs affect Catalyst 9300?"

Output Formats:
  text     - Plain text output (default)
  json     - JSON formatted output
  markdown - Markdown formatted output

Exit Codes:
  0 - Success
  1 - Error occurred
  2 - All queries failed (batch mode)
"""
    )

    parser.add_argument(
        "query",
        nargs="?",
        help="Query to execute (required unless using --batch)"
    )

    parser.add_argument(
        "--batch",
        type=str,
        metavar="FILE",
        help="Execute queries from a file (one query per line)"
    )

    parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="text",
        help="Output format (default: text)"
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose output"
    )

    parser.add_argument(
        "--model",
        type=str,
        default="anthropic/claude-3.5-sonnet",
        help="OpenRouter model to use (default: anthropic/claude-3.5-sonnet)"
    )

    parser.add_argument(
        "--mcp-url",
        type=str,
        help="MCP server URL (overrides MCP_SERVER_URL env var)"
    )

    args = parser.parse_args()

    # Validate arguments
    if not args.query and not args.batch:
        parser.error("Either provide a query or use --batch with a file")

    if args.query and args.batch:
        parser.error("Cannot use both query and --batch options")

    try:
        # Get MCP server URL
        mcp_server_url = args.mcp_url or os.getenv("MCP_SERVER_URL", "http://localhost:3000/mcp")
        mcp_auth_token = os.getenv("MCP_AUTH_TOKEN", "")

        if args.verbose:
            print(f"🔌 Connecting to MCP server at {mcp_server_url}...", file=sys.stderr)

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
                if args.verbose:
                    print(f"✅ Loaded {len(cisco_tools)} Cisco Support tools", file=sys.stderr)

                # Create the OpenAI model
                model = ChatOpenAI(
                    model=args.model,
                    api_key=os.getenv("OPENROUTER_API_KEY"),
                    base_url="https://openrouter.ai/api/v1",
                    default_headers={
                        "HTTP-Referer": "http://localhost:3000",
                        "X-Title": "LangChain Cisco MCP CLI",
                    }
                )

                # Create prompt template
                prompt = ChatPromptTemplate.from_messages([
                    ("system", """You are a helpful Cisco Support AI assistant.
Provide accurate, concise information about Cisco products and issues."""),
                    ("human", "{input}"),
                    MessagesPlaceholder(variable_name="agent_scratchpad"),
                ])

                # Create agent
                agent = create_tool_calling_agent(model, cisco_tools, prompt)
                agent_executor = AgentExecutor(
                    agent=agent,
                    tools=cisco_tools,
                    verbose=False,
                    handle_parsing_errors=True,
                )

                # Execute query or batch
                if args.batch:
                    # Read queries from file
                    try:
                        with open(args.batch, 'r') as f:
                            queries = [line.strip() for line in f if line.strip()]

                        if not queries:
                            print(f"Error: No queries found in {args.batch}", file=sys.stderr)
                            sys.exit(1)

                        if args.verbose:
                            print(f"📋 Loaded {len(queries)} queries from {args.batch}", file=sys.stderr)

                        outputs, successes = await execute_batch(
                            agent_executor,
                            queries,
                            args.format,
                            args.verbose
                        )

                        # Print all outputs
                        for output in outputs:
                            print(output)
                            if args.format == "text" and len(outputs) > 1:
                                print("\n" + "-"*70 + "\n")

                        if args.verbose:
                            print(f"\n✅ Completed: {successes}/{len(queries)} successful", file=sys.stderr)

                        # Exit with code 2 if all failed
                        if successes == 0:
                            sys.exit(2)

                    except FileNotFoundError:
                        print(f"Error: File not found: {args.batch}", file=sys.stderr)
                        sys.exit(1)

                else:
                    # Execute single query
                    output, success = await execute_query(
                        agent_executor,
                        args.query,
                        args.format,
                        args.verbose
                    )

                    print(output)

                    if not success:
                        sys.exit(1)

    except KeyboardInterrupt:
        if args.verbose:
            print("\n\n👋 Interrupted by user", file=sys.stderr)
        sys.exit(130)

    except Exception as e:
        print(f"Fatal Error: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
