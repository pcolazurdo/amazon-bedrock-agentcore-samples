# Manual Testing Guide for Bedrock Migration

This guide provides instructions for manually testing the Web Search Agent after migration to AWS Bedrock.

## Prerequisites

1. **AWS Credentials**: Ensure you have valid AWS credentials configured
   ```bash
   aws configure
   # OR
   mwinit  # For Amazon internal users
   ```

2. **Environment Variables**: Set up required environment variables
   ```bash
   export MCP_REGION=us-west-2
   export MEMORY_ID=<your-memory-id>
   export TAVILY_API_KEY=<your-tavily-api-key>
   ```

3. **Bedrock Access**: Ensure your AWS account has access to:
   - `bedrock:InvokeModel`
   - `bedrock:InvokeModelWithResponseStream`
   - Model: `anthropic.claude-sonnet-4-20250514-v1:0`

## Test Categories

### 1. Basic Functionality Tests

#### Test 1.1: Simple Query
**Objective**: Verify basic agent response without tools

**Steps**:
1. Start the agent using the test script:
   ```bash
   uv run test/connect_agent.py --agent websearch
   ```

2. Send a simple query:
   ```
   What is AWS Lambda?
   ```

**Expected Results**:
- Agent responds with streaming text
- Response is coherent and relevant
- No errors in logs
- Task completes successfully

#### Test 1.2: Streaming Behavior
**Objective**: Verify real-time token streaming

**Steps**:
1. Send a query that requires a longer response:
   ```
   Explain the differences between AWS EC2, ECS, and EKS in detail.
   ```

**Expected Results**:
- Tokens appear incrementally (not all at once)
- Streaming is smooth without long pauses
- Full response is accumulated correctly

### 2. Web Search Tool Tests

#### Test 2.1: Basic Web Search
**Objective**: Verify web search tool execution

**Steps**:
1. Send a query that requires web search:
   ```
   Search for the latest AWS Lambda pricing updates
   ```

**Expected Results**:
- Agent recognizes need for web search
- `web_search_impl` tool is called
- Search results are returned from Tavily
- Agent synthesizes results into response
- Tool execution logs show successful call

#### Test 2.2: Web Search with Parameters
**Objective**: Test web search with custom parameters

**Steps**:
1. Send a query with specific requirements:
   ```
   Find recent AWS blog posts from the last 7 days about serverless
   ```

**Expected Results**:
- Tool is called with `recency_days` parameter
- Results are filtered by recency
- Agent uses the filtered results

#### Test 2.3: Multiple Web Searches
**Objective**: Test multiple tool calls in one conversation

**Steps**:
1. Send a query requiring multiple searches:
   ```
   Compare AWS Lambda and Google Cloud Functions pricing and features
   ```

**Expected Results**:
- Multiple web search tool calls are made
- Each search has appropriate query
- Agent synthesizes information from all searches

### 3. Memory Integration Tests

#### Test 3.1: Save to Memory
**Objective**: Verify memory storage functionality

**Steps**:
1. Send a query to save information:
   ```
   Remember that my preferred AWS region is us-west-2
   ```

**Expected Results**:
- Memory tool is called
- Information is saved successfully
- Agent confirms the save

#### Test 3.2: Retrieve from Memory
**Objective**: Verify memory retrieval functionality

**Steps**:
1. After Test 3.1, send a query:
   ```
   What is my preferred AWS region?
   ```

**Expected Results**:
- Memory retrieval tool is called
- Correct information is retrieved
- Agent responds with saved preference

#### Test 3.3: Conversation History
**Objective**: Test conversation context retention

**Steps**:
1. Send a series of related queries:
   ```
   Query 1: What is AWS S3?
   Query 2: How much does it cost?
   Query 3: What are the storage classes?
   ```

**Expected Results**:
- Agent maintains context across queries
- "it" and "the storage classes" refer to S3
- Responses build on previous context

### 4. Error Handling Tests

#### Test 4.1: Invalid Tool Input
**Objective**: Test error handling for malformed tool calls

**Steps**:
1. This is tested automatically by the agent
2. Monitor logs for any tool execution errors

**Expected Results**:
- Errors are caught and logged
- Agent recovers gracefully
- User receives helpful error message

#### Test 4.2: Tavily API Failure
**Objective**: Test handling of external API failures

**Steps**:
1. Temporarily set invalid TAVILY_API_KEY
2. Send a query requiring web search

**Expected Results**:
- Error is caught and logged
- Agent informs user of search failure
- Agent continues to function for non-search queries

#### Test 4.3: Bedrock Throttling
**Objective**: Test handling of rate limiting

**Steps**:
1. Send multiple rapid queries
2. Monitor for throttling errors

**Expected Results**:
- Throttling is detected
- Exponential backoff is applied
- Requests eventually succeed

### 5. A2A Protocol Compatibility Tests

#### Test 5.1: Task Lifecycle
**Objective**: Verify A2A task management

**Steps**:
1. Send a query and monitor task events
2. Check task status transitions

**Expected Results**:
- Task is created
- Task moves to "working" state
- Task completes successfully
- Final artifact is added

#### Test 5.2: Task Cancellation
**Objective**: Test task cancellation

**Steps**:
1. Send a long-running query
2. Cancel the task before completion

**Expected Results**:
- Cancellation is detected
- Streaming stops
- Task status is updated to cancelled

#### Test 5.3: Session Management
**Objective**: Verify session isolation

**Steps**:
1. Create two separate sessions
2. Save different information in each
3. Verify information doesn't leak between sessions

**Expected Results**:
- Each session has isolated memory
- No cross-session data leakage

### 6. Performance Tests

#### Test 6.1: Response Latency
**Objective**: Measure time to first token

**Steps**:
1. Send a simple query
2. Measure time from request to first token

**Expected Results**:
- First token within 2-3 seconds
- Comparable to OpenAI version

#### Test 6.2: Tool Execution Latency
**Objective**: Measure tool call overhead

**Steps**:
1. Send a query requiring web search
2. Measure time for tool execution

**Expected Results**:
- Tool execution completes within 5 seconds
- No significant overhead from Bedrock

### 7. AWS-Specific Query Tests

#### Test 7.1: AWS Documentation Search
**Objective**: Test domain-specific queries

**Test Queries**:
```
1. How do I configure VPC endpoints for S3?
2. What are the best practices for AWS Lambda cold starts?
3. How do I set up cross-region replication in DynamoDB?
4. What is the difference between AWS Fargate and EC2?
5. How do I troubleshoot CloudFormation stack failures?
```

**Expected Results**:
- Relevant AWS documentation is found
- Responses are accurate and helpful
- Technical details are correct

#### Test 7.2: Recent AWS Updates
**Objective**: Test recency filtering

**Test Queries**:
```
1. What are the latest AWS announcements from re:Invent?
2. Find recent updates to AWS Lambda
3. What new features were added to S3 this month?
```

**Expected Results**:
- Recent information is prioritized
- Recency parameters are used correctly

## Test Execution Checklist

- [ ] All unit tests pass (`test_tool_conversion_standalone.py`)
- [ ] All tool execution tests pass (`test_tool_execution_unit.py`)
- [ ] All integration tests pass (`test_bedrock_integration.py`)
- [ ] Basic functionality tests completed
- [ ] Web search tool tests completed
- [ ] Memory integration tests completed
- [ ] Error handling tests completed
- [ ] A2A protocol tests completed
- [ ] Performance tests completed
- [ ] AWS-specific query tests completed

## Logging and Debugging

### Enable Debug Logging
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Key Log Messages to Monitor
- `📝 Calling Bedrock agent with prompt:`
- `🔄 Iteration X: Calling Bedrock converse_stream`
- `🔧 Tool use started:`
- `🔧 Executing tool:`
- `✅ Agent streaming completed successfully`
- `❌ Bedrock API error:`

### Common Issues and Solutions

#### Issue: "Missing MEMORY_ID environment variable"
**Solution**: Set MEMORY_ID in your environment or .env file

#### Issue: "CredentialRetrievalError"
**Solution**: Run `mwinit` or configure AWS credentials

#### Issue: "AccessDeniedException"
**Solution**: Ensure IAM role has Bedrock permissions

#### Issue: "ModelErrorException"
**Solution**: Verify model ID is correct and available in your region

## Success Criteria

The migration is successful if:

1. ✅ All automated tests pass
2. ✅ Basic queries work without errors
3. ✅ Web search tool executes correctly
4. ✅ Memory tools function properly
5. ✅ Streaming works smoothly
6. ✅ Error handling is robust
7. ✅ A2A protocol compatibility maintained
8. ✅ Performance is acceptable
9. ✅ AWS-specific queries return accurate results

## Reporting Issues

When reporting issues, include:
- Query that caused the issue
- Full error message and stack trace
- Relevant log output
- Environment details (region, model ID, etc.)
- Steps to reproduce

## Next Steps

After successful manual testing:
1. Update CloudFormation templates
2. Deploy to test environment
3. Run integration tests in deployed environment
4. Perform load testing
5. Deploy to production
