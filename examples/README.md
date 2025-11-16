# LangChain Examples for Cisco MCP Server

This directory contains comprehensive examples demonstrating various ways to use LangChain with the Cisco Support MCP server. Each example showcases different patterns, features, and use cases.

## Prerequisites

Before running any examples, ensure you have:

1. **Set up the MCP server** - See [MCP Server Setup](../README.md#mcp-server-setup) in the main README
2. **Installed dependencies** - Run `pip install -r requirements.txt` from the project root
3. **Configured environment variables** - Create a `.env` file with required credentials (see main README)

## Examples Overview

### 1. Interactive Chat Bot (`interactive_chat.py`)

An interactive command-line chat interface with conversation memory.

**Features:**
- Continuous conversation with context retention
- Conversation history management
- Interactive commands (clear, help, exit)
- User-friendly interface

**Usage:**
```bash
python examples/interactive_chat.py
```

**Best for:**
- Exploratory research
- Learning about Cisco APIs
- Multi-turn conversations
- Ad-hoc queries

---

### 2. Streaming Responses (`streaming_example.py`)

Real-time streaming of agent responses for better user experience.

**Features:**
- Token-by-token output streaming
- Real-time tool call visibility
- Immediate feedback on long queries
- Multiple streaming examples

**Usage:**
```bash
python examples/streaming_example.py
```

**Best for:**
- Long-running queries
- Complex searches requiring multiple tool calls
- User interfaces requiring real-time feedback
- Production applications with UX requirements

---

### 3. Batch Processing (`batch_processing.py`)

Concurrent processing of multiple queries for efficient bulk analysis.

**Features:**
- Concurrent query execution with configurable limits
- Aggregate results and summary reports
- Performance metrics tracking
- JSON output for further processing
- Error handling for individual queries

**Usage:**
```bash
python examples/batch_processing.py
```

**Best for:**
- Bulk analysis of products or vulnerabilities
- Generating reports across multiple queries
- Performance testing
- Automated monitoring and alerting

---

### 4. Custom Prompt Templates (`custom_prompts.py`)

Different AI personas and prompt engineering strategies.

**Features:**
- Six specialized personas:
  - 🔒 Security Analyst - Security-focused responses
  - 🔧 Network Engineer - Technical troubleshooting
  - 📊 Product Manager - Lifecycle and planning
  - ⚡ Concise Technical - Brief, expert responses
  - 🎓 Beginner Friendly - Educational explanations
  - 🚨 Incident Responder - Rapid assessment
- Role-based response tailoring
- Comparison examples showing different perspectives

**Usage:**
```bash
python examples/custom_prompts.py
```

**Best for:**
- Tailoring responses to specific audiences
- Different organizational roles
- Learning prompt engineering techniques
- Creating specialized assistants

---

### 5. Robust Queries (`robust_queries.py`)

Production-ready error handling and retry logic.

**Features:**
- Exponential backoff retry mechanism
- Timeout management
- Fallback query strategies
- Detailed logging and error reporting
- Connection resilience
- Batch processing with individual error handling

**Usage:**
```bash
python examples/robust_queries.py
```

**Best for:**
- Production deployments
- Unreliable network conditions
- Mission-critical applications
- Automated systems requiring reliability

---

### 6. CLI Tool (`cli_tool.py`)

Command-line interface for quick queries and scripting.

**Features:**
- Single query execution
- Batch queries from file
- Multiple output formats (text, JSON, markdown)
- Configurable verbosity
- Exit codes for scripting
- Model selection

**Usage:**
```bash
# Single query
python examples/cli_tool.py "Find critical bugs in IOS-XE"

# JSON output
python examples/cli_tool.py --format json "Search for PSIRT advisories"

# Batch from file
python examples/cli_tool.py --batch queries.txt

# Verbose mode
python examples/cli_tool.py --verbose "What bugs affect Catalyst 9300?"

# Help
python examples/cli_tool.py --help
```

**Example batch file (`queries.txt`):**
```
Find critical bugs in Cisco IOS-XE
Search for high-severity PSIRT advisories
What products are reaching end-of-life?
```

**Best for:**
- Shell scripting and automation
- CI/CD pipelines
- Quick one-off queries
- Integration with other command-line tools

---

## Common Patterns

### Environment Variables

All examples use the following environment variables from `.env`:

```env
OPENROUTER_API_KEY=your_openrouter_api_key
MCP_SERVER_URL=http://localhost:3000/mcp
MCP_AUTH_TOKEN=your_mcp_auth_token  # Optional
```

### Model Selection

Most examples use `anthropic/claude-3.5-sonnet` by default. You can modify the model in each example:

```python
model = ChatOpenAI(
    model="anthropic/claude-3.5-sonnet",  # Change this
    api_key=os.getenv("OPENROUTER_API_KEY"),
    base_url="https://openrouter.ai/api/v1",
)
```

Available models include:
- `anthropic/claude-3.5-sonnet`
- `openai/gpt-4-turbo`
- `google/gemini-pro-1.5`
- `meta-llama/llama-3.1-70b-instruct`
- See [OpenRouter Models](https://openrouter.ai/models) for more options

### Error Handling

For production use, we recommend following the patterns in `robust_queries.py`:

- Implement retry logic with exponential backoff
- Set appropriate timeouts
- Handle connection failures gracefully
- Log errors for debugging
- Provide fallback strategies

## Example Queries

Here are some example queries you can try with any of the examples:

### Bug Search
- "Find critical bugs in Cisco IOS-XE from the last 30 days"
- "Search for bugs affecting Catalyst 9200 series"
- "What bugs are related to memory leaks in ASR 1000?"

### Security (PSIRT)
- "Find high-severity security vulnerabilities affecting network devices"
- "What are the latest PSIRT advisories from the last 60 days?"
- "Search for CVEs affecting Cisco IOS-XE version 17.3"

### End-of-Life (EoX)
- "When is the Catalyst 3850 reaching end-of-life?"
- "Show me end-of-life information for ISR 4000 series"
- "What products are in the last day of support?"

### Product Information
- "What are the specifications for Catalyst 9300 switches?"
- "Show me information about ASR 1001-X routers"

## Customization Tips

### Adjusting Concurrency

In `batch_processing.py`, adjust the concurrency limit:

```python
results = await process_batch(
    agent_executor,
    batch_queries,
    max_concurrent=3  # Increase or decrease based on your needs
)
```

### Timeout Configuration

Modify timeouts in `robust_queries.py`:

```python
retry_config = RetryConfig(
    max_retries=3,
    initial_delay=1.0,
    timeout=120.0  # Adjust timeout in seconds
)
```

### Custom System Prompts

Create your own personas in `custom_prompts.py`:

```python
PROMPTS["my_custom_role"] = {
    "name": "My Custom Role",
    "description": "Description of the role",
    "system_prompt": "Your custom system prompt here..."
}
```

## Troubleshooting

### Connection Issues

If you get connection errors:
1. Verify the MCP server is running: `curl http://localhost:3000/sse`
2. Check the `MCP_SERVER_URL` in your `.env` file
3. Ensure your `MCP_AUTH_TOKEN` is correct (if using authentication)

### OpenRouter API Errors

If you get API errors:
1. Verify your `OPENROUTER_API_KEY` is valid
2. Check your OpenRouter account balance
3. Ensure the model you selected is available

### Import Errors

If you get import errors:
1. Run examples from the project root directory
2. Ensure all dependencies are installed: `pip install -r requirements.txt`
3. Verify you're using Python 3.10 or higher

### Tool Not Found Errors

If specific tools aren't available:
1. Check which APIs are enabled on your MCP server (`SUPPORT_API` environment variable)
2. Verify the MCP server is properly connected to Cisco APIs
3. Check Cisco API credentials

## Next Steps

1. **Start Simple**: Begin with `interactive_chat.py` to explore the APIs
2. **Learn Patterns**: Study `custom_prompts.py` for prompt engineering techniques
3. **Go Production**: Use patterns from `robust_queries.py` for reliable applications
4. **Automate**: Use `cli_tool.py` for scripting and automation
5. **Scale Up**: Apply `batch_processing.py` for bulk analysis

## Contributing

Have an idea for a new example? Contributions are welcome! Please submit a pull request with:
- A well-documented example file
- Usage instructions
- Example queries that showcase the feature
- Update this README with the new example

## Related Documentation

- [Main README](../README.md) - Project overview and setup
- [MCP Server Docs](https://github.com/sieteunoseis/mcp-cisco-support) - MCP server documentation
- [LangChain Docs](https://python.langchain.com/) - LangChain documentation
- [OpenRouter Models](https://openrouter.ai/models) - Available AI models

## License

MIT - Same as the main project
