# Web Search Agent

A specialized agent for performing web searches and providing remediation strategies for AWS infrastructure issues. This agent is part of the A2A Multi-Agent System and uses **AWS Bedrock** with Claude Sonnet 4 for natural language processing.

## Overview

The Web Search Agent handles queries that require external information gathering, particularly for:
- AWS infrastructure troubleshooting and remediation strategies
- Best practices for AWS service optimization
- Current documentation and solutions for AWS-related issues

## Architecture

### Core Components

- **Agent Implementation** (`agent.py`): Bedrock-based agent using Claude Sonnet 4 model
- **Agent Executor** (`agent_executor.py`): Handles A2A protocol integration and task lifecycle
- **Tools** (`tools.py`): Web search functionality via Tavily API and memory management
- **Memory Integration** (`memory_tool.py`): AgentCore memory service integration

### Technology Stack

- **LLM Provider**: AWS Bedrock (Claude Sonnet 4 - `anthropic.claude-sonnet-4-20250514-v1:0`)
- **Search API**: Tavily API for web search capabilities
- **Runtime**: Amazon Bedrock AgentCore
- **Protocol**: A2A (Agent-to-Agent) using JSON-RPC 2.0
- **Authentication**: AWS Cognito OAuth 2.0

## Prerequisites

### Required

1. **AWS Credentials**: Configured via AWS CLI or environment variables
   - Must have permissions for `bedrock:InvokeModel` and `bedrock:InvokeModelWithResponseStream`
   - Region: `us-west-2` (Oregon)

2. **Tavily API Key**: For web search functionality
   - Sign up at [tavily.com](https://tavily.com)

3. **Python 3.13+**: Specified in `.python-version`

4. **uv Package Manager**: Modern Python package manager
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

### AWS Bedrock Model Access

Ensure you have access to the Claude Sonnet 4 model in your AWS account:
1. Navigate to AWS Bedrock console
2. Go to "Model access" in the left sidebar
3. Request access to "Anthropic Claude Sonnet 4" if not already enabled

## Setup

### 1. Install Dependencies

```bash
cd web_search_openai_agents
uv sync
```

### 2. Configure Environment Variables

Copy the example environment file and configure:

```bash
cp .env.example .env
```

Edit `.env` with your configuration:

```bash
# AWS Configuration
# AWS credentials are required for Bedrock access
# Use AWS CLI configuration or set these environment variables:
# AWS_ACCESS_KEY_ID=your_access_key_id
# AWS_SECRET_ACCESS_KEY=your_secret_access_key
# AWS_SESSION_TOKEN=your_session_token (if using temporary credentials)
MCP_REGION=us-west-2

# AgentCore Runtime Configuration
AGENTCORE_RUNTIME_URL=https://your-agentcore-runtime-url

# Memory Configuration
MEMORY_ID=your_memory_id

# Tavily API Configuration (for web search functionality)
TAVILY_API_KEY=your_tavily_api_key
```

### 3. AWS Credentials Configuration

The agent uses AWS Bedrock and requires valid AWS credentials. You can configure credentials in several ways:

**Option 1: AWS CLI (Recommended)**
```bash
aws configure
```

**Option 2: Environment Variables**
```bash
export AWS_ACCESS_KEY_ID=your_access_key_id
export AWS_SECRET_ACCESS_KEY=your_secret_access_key
export AWS_REGION=us-west-2
```

**Option 3: IAM Role (for EC2/ECS deployments)**
- Attach an IAM role with Bedrock permissions to your compute resource

## Running the Agent

### Local Development

```bash
uv run main.py
```

The agent will start and listen for A2A protocol requests on the configured port.

### Docker Deployment

```bash
docker build -t web-search-agent .
docker run -p 8080:8080 --env-file .env web-search-agent
```

## Tools

The agent provides the following tools:

### 1. Web Search (`web_search_impl`)
Performs web searches using Tavily API to find relevant information.

**Parameters:**
- `query` (str): The search query

**Returns:** Search results with titles, URLs, and content snippets

### 2. Memory Tools
Integration with AgentCore memory service:
- `search_memory`: Search stored memories
- `add_memory`: Store new information
- `get_memory`: Retrieve specific memory by ID
- `delete_memory`: Remove stored memory

## Testing

### Unit Testing

```bash
uv run pytest
```

### Integration Testing

Test the agent using the provided test script:

```bash
# From project root
uv run test/connect_agent.py --agent websearch
```

### M2M Token Generation

For testing with A2A Inspector or other tools:

```bash
uv run scripts/get_m2m_token.py
```

## Development Tools

### A2A Inspector

Debug A2A protocol interactions:
1. Generate M2M token: `uv run scripts/get_m2m_token.py`
2. Open A2A Inspector in browser
3. Configure with agent endpoint and token

## API Permissions

The agent requires the following AWS IAM permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream"
      ],
      "Resource": "arn:aws:bedrock:us-west-2::foundation-model/anthropic.claude-sonnet-4-20250514-v1:0"
    }
  ]
}
```

## Configuration

### Model Configuration

The agent uses Claude Sonnet 4 by default. To change the model, update `MODEL_ID` in `agent.py`:

```python
MODEL_ID = "anthropic.claude-sonnet-4-20250514-v1:0"
```

### Region Configuration

The agent operates in `us-west-2` by default. Update `MCP_REGION` in `.env` to change regions (ensure Bedrock is available in your target region).

## Troubleshooting

### Common Issues

**1. "AccessDeniedException" from Bedrock**
- Verify AWS credentials are configured correctly
- Ensure IAM permissions include `bedrock:InvokeModel` and `bedrock:InvokeModelWithResponseStream`
- Check that Claude Sonnet 4 model access is enabled in Bedrock console

**2. "ThrottlingException" from Bedrock**
- The agent implements exponential backoff automatically
- Consider requesting quota increases in AWS Service Quotas

**3. "Missing MEMORY_ID environment variable"**
- Ensure `.env` file contains `MEMORY_ID` configuration
- Verify AgentCore runtime is deployed and memory service is accessible

**4. Tavily API errors**
- Verify `TAVILY_API_KEY` is set correctly in `.env`
- Check Tavily API quota and rate limits

## Architecture Notes

### Migration from OpenAI to Bedrock

This agent was migrated from OpenAI Agents SDK to AWS Bedrock to:
- Reduce external API dependencies
- Leverage AWS-native services for better integration
- Improve cost efficiency and control
- Maintain data sovereignty within AWS infrastructure

### Bedrock Integration Details

- Uses `converse_stream` API for streaming responses
- Implements tool calling via Bedrock's native tool format
- Handles multi-turn conversations with tool execution loops
- Supports both synchronous and asynchronous tool functions

## Contributing

When adding new tools:
1. Define the tool function in `tools.py`
2. Add comprehensive docstrings with parameter descriptions
3. Include type hints for all parameters
4. The agent automatically converts Python functions to Bedrock tool format

## License

See project root LICENSE file.
