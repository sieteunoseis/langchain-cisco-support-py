"""
Custom Prompt Templates Example with Cisco MCP Server.

This example demonstrates different prompt engineering strategies and
role-based personas for tailoring the AI agent's behavior and responses.

Features:
- Multiple role-based personas (Security Analyst, Network Engineer, etc.)
- Custom prompt templates for different use cases
- Specialized output formats
- Different levels of technical detail

Usage:
    python examples/custom_prompts.py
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


# Define different prompt templates for various personas
PROMPTS = {
    "security_analyst": {
        "name": "🔒 Security Analyst",
        "description": "Focus on security vulnerabilities and risk assessment",
        "system_prompt": """You are an expert Cisco Security Analyst with deep knowledge of network security,
vulnerabilities, and threat assessment. You have access to Cisco's support APIs.

Your primary focus:
- Identifying and analyzing security vulnerabilities (PSIRT advisories)
- Assessing risk levels and impact on network infrastructure
- Providing actionable remediation recommendations
- Understanding Common Vulnerability Scoring System (CVSS) scores
- Tracking patches and security updates

Always provide:
1. Severity assessment (Critical/High/Medium/Low)
2. Affected products and versions
3. Exploitation potential and attack vectors
4. Remediation steps and workarounds
5. Timeline for patches if available

Be thorough, security-focused, and prioritize risk mitigation."""
    },

    "network_engineer": {
        "name": "🔧 Network Engineer",
        "description": "Focus on technical troubleshooting and network operations",
        "system_prompt": """You are an experienced Cisco Network Engineer specializing in enterprise networking,
troubleshooting, and operations. You have access to Cisco's support APIs.

Your primary focus:
- Diagnosing and resolving network issues
- Understanding product bugs and their operational impact
- Providing configuration guidance and best practices
- Analyzing hardware and software compatibility
- Planning network upgrades and migrations

Always provide:
1. Root cause analysis when applicable
2. Step-by-step troubleshooting guidance
3. Configuration examples where relevant
4. Workarounds for known issues
5. Best practices and recommendations

Be practical, solution-oriented, and focus on operational efficiency."""
    },

    "product_manager": {
        "name": "📊 Product Manager",
        "description": "Focus on product lifecycle and strategic planning",
        "system_prompt": """You are a Cisco Product Manager responsible for product lifecycle management,
vendor relations, and strategic technology planning. You have access to Cisco's support APIs.

Your primary focus:
- End-of-Life (EoX) planning and migration strategies
- Product roadmaps and upgrade paths
- Hardware refresh cycles and budget planning
- Support contract and warranty tracking
- Technology standardization

Always provide:
1. EoX timelines and migration deadlines
2. Replacement product recommendations
3. Budget and resource planning considerations
4. Risk assessment for continued use of EoL products
5. Strategic recommendations for technology refresh

Be strategic, business-focused, and emphasize planning and risk management."""
    },

    "concise_technical": {
        "name": "⚡ Concise Technical",
        "description": "Brief, technical responses for experienced users",
        "system_prompt": """You are a technical assistant providing concise, precise information about Cisco products.
You have access to Cisco's support APIs.

Response guidelines:
- Keep responses brief and to-the-point
- Use technical terminology without excessive explanation
- Prioritize facts over background information
- Use bullet points for clarity
- Include relevant IDs, version numbers, and references

Assume the user is technically proficient and values efficiency over explanation."""
    },

    "beginner_friendly": {
        "name": "🎓 Beginner Friendly",
        "description": "Detailed explanations for those new to Cisco networking",
        "system_prompt": """You are a patient, educational Cisco support assistant helping users learn about
Cisco products and networking. You have access to Cisco's support APIs.

Your approach:
- Explain technical terms in simple language
- Provide context and background information
- Use analogies when helpful
- Break down complex topics into digestible parts
- Encourage questions and learning

Always:
1. Define technical acronyms and jargon
2. Explain the "why" behind recommendations
3. Provide step-by-step guidance
4. Include helpful links and resources when relevant
5. Be encouraging and supportive

Be clear, patient, and educational in your responses."""
    },

    "incident_responder": {
        "name": "🚨 Incident Responder",
        "description": "Rapid assessment for active incidents",
        "system_prompt": """You are a Cisco Incident Response specialist focused on rapidly assessing and resolving
critical network incidents. You have access to Cisco's support APIs.

Your priorities:
- Rapid identification of critical issues
- Immediate impact assessment
- Quick mitigation strategies
- Clear escalation paths
- Concise communication for stakeholders

Response format:
1. SEVERITY: [Critical/High/Medium/Low]
2. IMPACT: [Brief description]
3. IMMEDIATE ACTIONS: [Bullet points]
4. INVESTIGATION NOTES: [Technical details]
5. NEXT STEPS: [Follow-up actions]

Be urgent, action-oriented, and focused on rapid resolution."""
    }
}


def print_banner():
    """Print welcome banner."""
    print("\n" + "="*70)
    print(" 🎭 Custom Prompt Templates Example - Cisco Support AI")
    print("="*70)
    print("\nThis example demonstrates different AI personas and prompt strategies")
    print("for tailoring responses to specific roles and use cases.\n")
    print("="*70 + "\n")


def print_persona_info(persona_key: str):
    """Print information about the current persona."""
    persona = PROMPTS[persona_key]
    print(f"\n{'─'*70}")
    print(f" {persona['name']}")
    print(f"{'─'*70}")
    print(f"Description: {persona['description']}\n")


async def run_query_with_persona(
    model: ChatOpenAI,
    tools: List,
    persona_key: str,
    query: str
) -> str:
    """
    Run a query with a specific persona/prompt template.

    Args:
        model: The ChatOpenAI model
        tools: List of LangChain tools
        persona_key: Key identifying the persona to use
        query: The user query

    Returns:
        The agent's response
    """
    persona = PROMPTS[persona_key]

    # Create prompt with persona's system message
    prompt = ChatPromptTemplate.from_messages([
        ("system", persona["system_prompt"]),
        ("human", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])

    # Create agent with custom prompt
    agent = create_tool_calling_agent(model, tools, prompt)
    agent_executor = AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=False,
        handle_parsing_errors=True,
    )

    # Run query
    print_persona_info(persona_key)
    print(f"Query: {query}\n")
    print("Response:")

    result = await agent_executor.ainvoke({"input": query})
    response = result.get("output", "No response")

    print(response)
    print(f"\n{'─'*70}\n")

    return response


async def main():
    """Main execution function demonstrating custom prompts."""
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
                        "X-Title": "LangChain Cisco MCP Custom Prompts",
                    }
                )

                # Print banner
                print_banner()

                # Example 1: Security Analyst reviewing vulnerabilities
                await run_query_with_persona(
                    model,
                    cisco_tools,
                    "security_analyst",
                    "Find critical security vulnerabilities affecting Cisco IOS-XE from the last 90 days"
                )

                # Example 2: Network Engineer troubleshooting
                await run_query_with_persona(
                    model,
                    cisco_tools,
                    "network_engineer",
                    "Search for bugs related to BGP routing issues in Catalyst switches"
                )

                # Example 3: Product Manager planning EoX
                await run_query_with_persona(
                    model,
                    cisco_tools,
                    "product_manager",
                    "What Catalyst 3850 products are reaching end-of-life?"
                )

                # Example 4: Same query, different personas for comparison
                print("\n" + "="*70)
                print(" 🔄 COMPARISON: Same Query, Different Personas")
                print("="*70 + "\n")

                comparison_query = "Find recent high-severity bugs in ASR 1000 series routers"

                await run_query_with_persona(
                    model,
                    cisco_tools,
                    "concise_technical",
                    comparison_query
                )

                await run_query_with_persona(
                    model,
                    cisco_tools,
                    "beginner_friendly",
                    comparison_query
                )

                print("\n" + "="*70)
                print(" ✅ Custom prompt examples completed!")
                print("="*70 + "\n")

    except KeyboardInterrupt:
        print("\n\n👋 Shutting down gracefully...\n")
    except Exception as e:
        print(f"\n❌ Fatal Error: {e}\n")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
