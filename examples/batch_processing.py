"""
Batch Processing Example with Cisco MCP Server.

This example demonstrates concurrent processing of multiple queries,
useful for bulk analysis of Cisco products, bugs, or security vulnerabilities.

Features:
- Process multiple queries concurrently for better performance
- Aggregate results from multiple searches
- Generate summary reports
- Error handling for individual query failures

Usage:
    python examples/batch_processing.py
"""

import os
import sys
import asyncio
import json
from typing import Any, Dict, List, Tuple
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


def print_banner():
    """Print welcome banner."""
    print("\n" + "="*70)
    print(" 📦 Batch Processing Example - Cisco Support AI")
    print("="*70)
    print("\nThis example demonstrates concurrent processing of multiple queries")
    print("for efficient bulk analysis of Cisco products and vulnerabilities.\n")
    print("="*70 + "\n")


async def process_query(
    agent_executor: AgentExecutor,
    query: str,
    query_id: int
) -> Tuple[int, str, str, bool]:
    """
    Process a single query and return results.

    Args:
        agent_executor: The LangChain agent executor
        query: The user query to process
        query_id: Unique identifier for this query

    Returns:
        Tuple of (query_id, query, result, success)
    """
    try:
        print(f"  🔄 [{query_id}] Starting: {query[:60]}...")

        response = await agent_executor.ainvoke({"input": query})
        result = response.get("output", "No response")

        print(f"  ✅ [{query_id}] Completed")
        return (query_id, query, result, True)

    except Exception as e:
        print(f"  ❌ [{query_id}] Failed: {str(e)}")
        return (query_id, query, f"Error: {str(e)}", False)


async def process_batch(
    agent_executor: AgentExecutor,
    queries: List[str],
    max_concurrent: int = 3
) -> List[Tuple[int, str, str, bool]]:
    """
    Process multiple queries concurrently with a concurrency limit.

    Args:
        agent_executor: The LangChain agent executor
        queries: List of queries to process
        max_concurrent: Maximum number of concurrent queries (default: 3)

    Returns:
        List of results as tuples
    """
    print(f"\n📊 Processing {len(queries)} queries with max {max_concurrent} concurrent...")
    print(f"{'─'*70}\n")

    # Create semaphore to limit concurrency
    semaphore = asyncio.Semaphore(max_concurrent)

    async def process_with_semaphore(query: str, query_id: int):
        async with semaphore:
            return await process_query(agent_executor, query, query_id)

    # Process all queries concurrently with limit
    tasks = [
        process_with_semaphore(query, i + 1)
        for i, query in enumerate(queries)
    ]

    results = await asyncio.gather(*tasks)

    return results


def print_summary_report(results: List[Tuple[int, str, str, bool]]):
    """
    Print a summary report of batch processing results.

    Args:
        results: List of query results
    """
    print(f"\n{'='*70}")
    print(" 📋 BATCH PROCESSING SUMMARY REPORT")
    print(f"{'='*70}\n")

    successful = sum(1 for r in results if r[3])
    failed = len(results) - successful

    print(f"Total Queries: {len(results)}")
    print(f"✅ Successful: {successful}")
    print(f"❌ Failed: {failed}")
    print(f"Success Rate: {(successful/len(results)*100):.1f}%\n")

    print(f"{'─'*70}")
    print(" 📝 DETAILED RESULTS")
    print(f"{'─'*70}\n")

    for query_id, query, result, success in results:
        status = "✅" if success else "❌"
        print(f"{status} Query #{query_id}: {query}")
        print(f"   Result: {result[:200]}{'...' if len(result) > 200 else ''}")
        print()

    print("="*70 + "\n")


def save_results_to_file(results: List[Tuple[int, str, str, bool]], filename: str = None):
    """
    Save batch processing results to a JSON file.

    Args:
        results: List of query results
        filename: Output filename (optional, auto-generated if not provided)
    """
    if filename is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"batch_results_{timestamp}.json"

    output_data = {
        "timestamp": datetime.now().isoformat(),
        "total_queries": len(results),
        "successful": sum(1 for r in results if r[3]),
        "failed": sum(1 for r in results if not r[3]),
        "results": [
            {
                "query_id": query_id,
                "query": query,
                "result": result,
                "success": success
            }
            for query_id, query, result, success in results
        ]
    }

    with open(filename, "w") as f:
        json.dump(output_data, f, indent=2)

    print(f"💾 Results saved to: {filename}\n")


async def main():
    """Main execution function with batch processing examples."""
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
                        "X-Title": "LangChain Cisco MCP Batch Processing",
                    }
                )

                # Create prompt template
                prompt = ChatPromptTemplate.from_messages([
                    ("system", """You are a helpful Cisco Support AI assistant with access to Cisco's support APIs.

Provide concise, accurate information. Focus on the most important details."""),
                    ("human", "{input}"),
                    MessagesPlaceholder(variable_name="agent_scratchpad"),
                ])

                # Create agent with tools
                agent = create_tool_calling_agent(model, cisco_tools, prompt)
                agent_executor = AgentExecutor(
                    agent=agent,
                    tools=cisco_tools,
                    verbose=False,
                    handle_parsing_errors=True,
                )

                # Print banner
                print_banner()

                # Define batch queries for processing
                batch_queries = [
                    "Find critical bugs in Cisco IOS-XE reported in the last 30 days",
                    "Search for high-severity PSIRT advisories affecting network devices",
                    "What bugs affect Catalyst 9300 series switches?",
                    "Find recent security vulnerabilities in ASR 1000 series routers",
                    "Search for bugs related to memory leaks in Cisco products",
                    "What are the latest critical bugs affecting ISR 4000 series?",
                ]

                # Process queries in batch
                start_time = datetime.now()
                results = await process_batch(
                    agent_executor,
                    batch_queries,
                    max_concurrent=3  # Process 3 queries at a time
                )
                end_time = datetime.now()

                # Calculate processing time
                processing_time = (end_time - start_time).total_seconds()

                # Print summary report
                print_summary_report(results)

                # Print performance metrics
                print(f"{'='*70}")
                print(" ⚡ PERFORMANCE METRICS")
                print(f"{'='*70}\n")
                print(f"Total Processing Time: {processing_time:.2f} seconds")
                print(f"Average Time per Query: {processing_time/len(batch_queries):.2f} seconds")
                print(f"Queries per Second: {len(batch_queries)/processing_time:.2f}")
                print(f"\n{'='*70}\n")

                # Save results to file
                save_results_to_file(results)

    except KeyboardInterrupt:
        print("\n\n👋 Shutting down gracefully...\n")
    except Exception as e:
        print(f"\n❌ Fatal Error: {e}\n")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
