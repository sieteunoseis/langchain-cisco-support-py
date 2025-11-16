"""
Robust Queries with Error Handling Example.

This example demonstrates production-ready practices for handling errors,
implementing retry logic, and gracefully managing API failures when
working with the Cisco MCP Server.

Features:
- Exponential backoff retry logic
- Graceful error handling and recovery
- Timeout management
- Connection resilience
- Detailed logging and error reporting
- Fallback strategies

Usage:
    python examples/robust_queries.py
"""

import os
import sys
import asyncio
import logging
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

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class QueryError(Exception):
    """Custom exception for query errors."""
    pass


class RetryConfig:
    """Configuration for retry logic."""

    def __init__(
        self,
        max_retries: int = 3,
        initial_delay: float = 1.0,
        max_delay: float = 60.0,
        exponential_base: float = 2.0,
        timeout: float = 120.0
    ):
        self.max_retries = max_retries
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.timeout = timeout


async def execute_with_retry(
    agent_executor: AgentExecutor,
    query: str,
    config: RetryConfig = RetryConfig()
) -> Optional[str]:
    """
    Execute a query with exponential backoff retry logic.

    Args:
        agent_executor: The LangChain agent executor
        query: The user query to process
        config: Retry configuration

    Returns:
        The agent's response or None if all retries failed
    """
    last_error = None

    for attempt in range(config.max_retries):
        try:
            logger.info(f"Attempt {attempt + 1}/{config.max_retries} for query: {query[:60]}...")

            # Execute query with timeout
            result = await asyncio.wait_for(
                agent_executor.ainvoke({"input": query}),
                timeout=config.timeout
            )

            response = result.get("output", "No response")
            logger.info(f"✅ Query successful on attempt {attempt + 1}")
            return response

        except asyncio.TimeoutError:
            last_error = "Query timeout"
            logger.warning(f"⏱️  Timeout on attempt {attempt + 1}")

        except Exception as e:
            last_error = str(e)
            logger.warning(f"❌ Error on attempt {attempt + 1}: {str(e)}")

        # Don't sleep after the last attempt
        if attempt < config.max_retries - 1:
            # Calculate delay with exponential backoff
            delay = min(
                config.initial_delay * (config.exponential_base ** attempt),
                config.max_delay
            )
            logger.info(f"⏳ Retrying in {delay:.1f} seconds...")
            await asyncio.sleep(delay)

    logger.error(f"❌ All retry attempts failed. Last error: {last_error}")
    return None


async def execute_with_fallback(
    agent_executor: AgentExecutor,
    query: str,
    fallback_queries: List[str] = None,
    config: RetryConfig = RetryConfig()
) -> Dict[str, Any]:
    """
    Execute a query with fallback to alternative queries if the primary fails.

    Args:
        agent_executor: The LangChain agent executor
        query: The primary query to execute
        fallback_queries: List of alternative queries to try if primary fails
        config: Retry configuration

    Returns:
        Dictionary with result information
    """
    result = {
        "primary_query": query,
        "success": False,
        "response": None,
        "query_used": None,
        "attempts": 0
    }

    # Try primary query
    logger.info(f"🎯 Executing primary query: {query}")
    response = await execute_with_retry(agent_executor, query, config)

    if response:
        result["success"] = True
        result["response"] = response
        result["query_used"] = query
        return result

    # Try fallback queries if provided
    if fallback_queries:
        logger.info(f"🔄 Primary query failed, trying {len(fallback_queries)} fallback queries...")

        for i, fallback_query in enumerate(fallback_queries, 1):
            logger.info(f"🎯 Fallback {i}/{len(fallback_queries)}: {fallback_query}")
            response = await execute_with_retry(agent_executor, fallback_query, config)

            if response:
                result["success"] = True
                result["response"] = response
                result["query_used"] = fallback_query
                logger.info(f"✅ Fallback query {i} succeeded")
                return result

    logger.error("❌ All queries failed (primary and fallbacks)")
    return result


def print_banner():
    """Print welcome banner."""
    print("\n" + "="*70)
    print(" 🛡️  Robust Queries Example - Error Handling & Retry Logic")
    print("="*70)
    print("\nThis example demonstrates production-ready error handling,")
    print("retry logic, and fallback strategies for reliable queries.\n")
    print("="*70 + "\n")


async def main():
    """Main execution function demonstrating robust query patterns."""
    try:
        # Get MCP server URL from environment variable or use default
        mcp_server_url = os.getenv("MCP_SERVER_URL", "http://localhost:3000/mcp")
        mcp_auth_token = os.getenv("MCP_AUTH_TOKEN", "")

        logger.info(f"🔌 Connecting to MCP server at {mcp_server_url}...")

        # Create headers with authentication if token provided
        headers = {}
        if mcp_auth_token:
            headers["Authorization"] = f"Bearer {mcp_auth_token}"

        # Initialize MCP client via HTTP with retry logic
        max_connection_retries = 3
        connection_retry_delay = 2.0

        for attempt in range(max_connection_retries):
            try:
                async with streamablehttp_client(mcp_server_url, headers=headers) as (read, write, get_session_id):
                    async with ClientSession(read, write) as session:
                        await session.initialize()

                        # Convert MCP tools to LangChain tools
                        cisco_tools = await create_langchain_tools_from_mcp(session)
                        logger.info(f"✅ Loaded {len(cisco_tools)} Cisco Support tools")

                        # Create the OpenAI model configured for OpenRouter
                        model = ChatOpenAI(
                            model="anthropic/claude-3.5-sonnet",
                            api_key=os.getenv("OPENROUTER_API_KEY"),
                            base_url="https://openrouter.ai/api/v1",
                            request_timeout=60.0,  # Set timeout for API requests
                            default_headers={
                                "HTTP-Referer": "http://localhost:3000",
                                "X-Title": "LangChain Cisco MCP Robust Queries",
                            }
                        )

                        # Create prompt template
                        prompt = ChatPromptTemplate.from_messages([
                            ("system", """You are a helpful Cisco Support AI assistant with access to Cisco's support APIs.
Provide accurate, concise information about Cisco products and issues."""),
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
                            max_iterations=10,  # Limit iterations to prevent infinite loops
                        )

                        # Print banner
                        print_banner()

                        # Example 1: Simple retry with custom config
                        print(f"\n{'='*70}")
                        print(" Example 1: Query with Retry Logic")
                        print(f"{'='*70}\n")

                        retry_config = RetryConfig(
                            max_retries=3,
                            initial_delay=1.0,
                            exponential_base=2.0,
                            timeout=60.0
                        )

                        query1 = "Find critical bugs in Cisco IOS-XE from the last 30 days"
                        result1 = await execute_with_retry(agent_executor, query1, retry_config)

                        if result1:
                            print(f"\n✅ Success!\n{result1}\n")
                        else:
                            print("\n❌ Query failed after all retries\n")

                        # Example 2: Query with fallback strategies
                        print(f"\n{'='*70}")
                        print(" Example 2: Query with Fallback Strategies")
                        print(f"{'='*70}\n")

                        primary_query = "Search for recent critical security vulnerabilities in all Cisco products"
                        fallback_queries = [
                            "Find high-severity PSIRT advisories from the last 60 days",
                            "Search for security bugs in Cisco network devices",
                        ]

                        result2 = await execute_with_fallback(
                            agent_executor,
                            primary_query,
                            fallback_queries,
                            retry_config
                        )

                        print(f"\nResult:")
                        print(f"  Success: {result2['success']}")
                        print(f"  Query Used: {result2['query_used']}")
                        if result2['response']:
                            print(f"  Response: {result2['response'][:300]}...")
                        print()

                        # Example 3: Batch queries with individual error handling
                        print(f"\n{'='*70}")
                        print(" Example 3: Batch Queries with Error Handling")
                        print(f"{'='*70}\n")

                        queries = [
                            "Find bugs affecting Catalyst 9300 switches",
                            "Search for ASR 1000 end-of-life information",
                            "What are recent PSIRT advisories for ISR 4000?",
                        ]

                        results = []
                        for i, query in enumerate(queries, 1):
                            print(f"\n--- Query {i}/{len(queries)} ---")
                            result = await execute_with_retry(agent_executor, query, retry_config)
                            results.append({
                                "query": query,
                                "success": result is not None,
                                "response": result
                            })

                        # Summary
                        print(f"\n{'='*70}")
                        print(" 📊 BATCH RESULTS SUMMARY")
                        print(f"{'='*70}\n")

                        successful = sum(1 for r in results if r["success"])
                        print(f"Total Queries: {len(results)}")
                        print(f"Successful: {successful}")
                        print(f"Failed: {len(results) - successful}")
                        print(f"Success Rate: {(successful/len(results)*100):.1f}%\n")

                        print("="*70 + "\n")
                        logger.info("✅ All robust query examples completed")

                        # Successfully connected, break out of retry loop
                        break

            except Exception as e:
                logger.error(f"Connection attempt {attempt + 1} failed: {str(e)}")
                if attempt < max_connection_retries - 1:
                    logger.info(f"Retrying connection in {connection_retry_delay} seconds...")
                    await asyncio.sleep(connection_retry_delay)
                    connection_retry_delay *= 2  # Exponential backoff
                else:
                    raise

    except KeyboardInterrupt:
        logger.info("User interrupted execution")
        print("\n\n👋 Shutting down gracefully...\n")
    except Exception as e:
        logger.error(f"Fatal error: {str(e)}", exc_info=True)
        print(f"\n❌ Fatal Error: {e}\n")


if __name__ == "__main__":
    asyncio.run(main())
