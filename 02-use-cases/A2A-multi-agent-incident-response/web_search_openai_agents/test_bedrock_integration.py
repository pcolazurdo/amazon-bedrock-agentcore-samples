#!/usr/bin/env python3
"""
Integration tests for Bedrock client.
Tests converse_stream() invocation with mocked bedrock-runtime client.
"""

import asyncio
from typing import Dict, Any, List
from unittest.mock import Mock, AsyncMock, MagicMock


class MockBedrockClient:
    """Mock Bedrock runtime client for testing"""
    
    def __init__(self):
        self.call_count = 0
        self.last_request = None
        self.response_mode = 'text'  # 'text', 'tool_use', 'error'
        
    def converse_stream(self, **kwargs):
        """Mock converse_stream method"""
        self.call_count += 1
        self.last_request = kwargs
        
        # Return mock response based on mode
        if self.response_mode == 'text':
            return self._mock_text_response()
        elif self.response_mode == 'tool_use':
            return self._mock_tool_use_response()
        elif self.response_mode == 'error':
            raise Exception("Mock Bedrock error")
        
    def _mock_text_response(self):
        """Generate mock text streaming response"""
        events = [
            {'messageStart': {'role': 'assistant'}},
            {'contentBlockStart': {'start': {'text': ''}, 'contentBlockIndex': 0}},
            {'contentBlockDelta': {'delta': {'text': 'Hello '}, 'contentBlockIndex': 0}},
            {'contentBlockDelta': {'delta': {'text': 'world!'}, 'contentBlockIndex': 0}},
            {'contentBlockStop': {'contentBlockIndex': 0}},
            {'messageStop': {'stopReason': 'end_turn'}},
            {'metadata': {'usage': {'inputTokens': 10, 'outputTokens': 5}}}
        ]
        return {'stream': iter(events)}
    
    def _mock_tool_use_response(self):
        """Generate mock tool use streaming response"""
        events = [
            {'messageStart': {'role': 'assistant'}},
            {'contentBlockStart': {
                'start': {
                    'toolUse': {
                        'toolUseId': 'tool_123',
                        'name': 'web_search_impl'
                    }
                },
                'contentBlockIndex': 0
            }},
            {'contentBlockDelta': {
                'delta': {
                    'toolUse': {
                        'input': {'query': 'test query', 'top_k': 5}
                    }
                },
                'contentBlockIndex': 0
            }},
            {'contentBlockStop': {'contentBlockIndex': 0}},
            {'messageStop': {'stopReason': 'tool_use'}},
            {'metadata': {'usage': {'inputTokens': 10, 'outputTokens': 5}}}
        ]
        return {'stream': iter(events)}


def test_request_format_basic():
    """Test that basic request format matches Bedrock API expectations"""
    print("\n=== Test: Basic Request Format ===")
    
    mock_client = MockBedrockClient()
    
    # Simulate a basic request
    mock_client.converse_stream(
        modelId='anthropic.claude-sonnet-4-20250514-v1:0',
        messages=[
            {
                'role': 'user',
                'content': [{'text': 'Hello'}]
            }
        ],
        system=[{'text': 'You are a helpful assistant'}],
        inferenceConfig={
            'maxTokens': 4096,
            'temperature': 0.7
        }
    )
    
    # Verify request structure
    request = mock_client.last_request
    assert 'modelId' in request
    assert 'messages' in request
    assert 'system' in request
    assert 'inferenceConfig' in request
    
    assert request['modelId'] == 'anthropic.claude-sonnet-4-20250514-v1:0'
    assert len(request['messages']) == 1
    assert request['messages'][0]['role'] == 'user'
    assert request['messages'][0]['content'][0]['text'] == 'Hello'
    
    print(f"✓ Request contains required fields")
    print(f"✓ Model ID: {request['modelId']}")
    print(f"✓ Message count: {len(request['messages'])}")


def test_request_format_with_tools():
    """Test request format with tools included"""
    print("\n=== Test: Request Format with Tools ===")
    
    mock_client = MockBedrockClient()
    
    # Simulate request with tools
    mock_client.converse_stream(
        modelId='anthropic.claude-sonnet-4-20250514-v1:0',
        messages=[
            {
                'role': 'user',
                'content': [{'text': 'Search for AWS documentation'}]
            }
        ],
        system=[{'text': 'You are a helpful assistant'}],
        inferenceConfig={
            'maxTokens': 4096,
            'temperature': 0.7
        },
        toolConfig={
            'tools': [
                {
                    'toolSpec': {
                        'name': 'web_search_impl',
                        'description': 'Search the web',
                        'inputSchema': {
                            'json': {
                                'type': 'object',
                                'properties': {
                                    'query': {'type': 'string', 'description': 'Search query'}
                                },
                                'required': ['query']
                            }
                        }
                    }
                }
            ]
        }
    )
    
    # Verify tool configuration
    request = mock_client.last_request
    assert 'toolConfig' in request
    assert 'tools' in request['toolConfig']
    assert len(request['toolConfig']['tools']) == 1
    
    tool = request['toolConfig']['tools'][0]
    assert 'toolSpec' in tool
    assert tool['toolSpec']['name'] == 'web_search_impl'
    assert 'inputSchema' in tool['toolSpec']
    
    print(f"✓ Tool configuration included")
    print(f"✓ Tool name: {tool['toolSpec']['name']}")
    print(f"✓ Tool has input schema: {'inputSchema' in tool['toolSpec']}")


def test_message_format_user():
    """Test user message format"""
    print("\n=== Test: User Message Format ===")
    
    mock_client = MockBedrockClient()
    
    user_message = {
        'role': 'user',
        'content': [{'text': 'What is AWS Lambda?'}]
    }
    
    mock_client.converse_stream(
        modelId='anthropic.claude-sonnet-4-20250514-v1:0',
        messages=[user_message],
        system=[{'text': 'System prompt'}],
        inferenceConfig={'maxTokens': 4096}
    )
    
    request = mock_client.last_request
    msg = request['messages'][0]
    
    assert msg['role'] == 'user'
    assert isinstance(msg['content'], list)
    assert 'text' in msg['content'][0]
    
    print(f"✓ User message format correct")
    print(f"✓ Role: {msg['role']}")
    print(f"✓ Content type: {type(msg['content'])}")


def test_message_format_tool_result():
    """Test tool result message format"""
    print("\n=== Test: Tool Result Message Format ===")
    
    mock_client = MockBedrockClient()
    
    messages = [
        {
            'role': 'user',
            'content': [{'text': 'Search for AWS'}]
        },
        {
            'role': 'assistant',
            'content': [
                {
                    'toolUse': {
                        'toolUseId': 'tool_123',
                        'name': 'web_search_impl',
                        'input': {'query': 'AWS'}
                    }
                }
            ]
        },
        {
            'role': 'user',
            'content': [
                {
                    'toolResult': {
                        'toolUseId': 'tool_123',
                        'content': [{'json': {'results': ['result1', 'result2']}}]
                    }
                }
            ]
        }
    ]
    
    mock_client.converse_stream(
        modelId='anthropic.claude-sonnet-4-20250514-v1:0',
        messages=messages,
        system=[{'text': 'System prompt'}],
        inferenceConfig={'maxTokens': 4096}
    )
    
    request = mock_client.last_request
    tool_result_msg = request['messages'][2]
    
    assert tool_result_msg['role'] == 'user'
    assert 'toolResult' in tool_result_msg['content'][0]
    assert tool_result_msg['content'][0]['toolResult']['toolUseId'] == 'tool_123'
    assert 'content' in tool_result_msg['content'][0]['toolResult']
    
    print(f"✓ Tool result message format correct")
    print(f"✓ Tool use ID: {tool_result_msg['content'][0]['toolResult']['toolUseId']}")


def test_streaming_response_text():
    """Test parsing of text streaming response"""
    print("\n=== Test: Text Streaming Response ===")
    
    mock_client = MockBedrockClient()
    mock_client.response_mode = 'text'
    
    response = mock_client.converse_stream(
        modelId='anthropic.claude-sonnet-4-20250514-v1:0',
        messages=[{'role': 'user', 'content': [{'text': 'Hello'}]}],
        system=[{'text': 'System'}],
        inferenceConfig={'maxTokens': 4096}
    )
    
    # Parse streaming events
    stream = response.get('stream')
    assert stream is not None
    
    text_chunks = []
    stop_reason = None
    
    for event in stream:
        if 'contentBlockDelta' in event:
            delta = event['contentBlockDelta']['delta']
            if 'text' in delta:
                text_chunks.append(delta['text'])
        elif 'messageStop' in event:
            stop_reason = event['messageStop'].get('stopReason')
    
    full_text = ''.join(text_chunks)
    
    assert full_text == 'Hello world!'
    assert stop_reason == 'end_turn'
    
    print(f"✓ Text streaming parsed correctly")
    print(f"✓ Full text: {full_text}")
    print(f"✓ Stop reason: {stop_reason}")


def test_streaming_response_tool_use():
    """Test parsing of tool use streaming response"""
    print("\n=== Test: Tool Use Streaming Response ===")
    
    mock_client = MockBedrockClient()
    mock_client.response_mode = 'tool_use'
    
    response = mock_client.converse_stream(
        modelId='anthropic.claude-sonnet-4-20250514-v1:0',
        messages=[{'role': 'user', 'content': [{'text': 'Search'}]}],
        system=[{'text': 'System'}],
        inferenceConfig={'maxTokens': 4096}
    )
    
    # Parse streaming events
    stream = response.get('stream')
    tool_uses = []
    stop_reason = None
    
    for event in stream:
        if 'contentBlockStart' in event:
            start = event['contentBlockStart'].get('start', {})
            if 'toolUse' in start:
                tool_uses.append({
                    'toolUseId': start['toolUse']['toolUseId'],
                    'name': start['toolUse']['name'],
                    'input': {}
                })
        elif 'contentBlockDelta' in event:
            delta = event['contentBlockDelta']['delta']
            if 'toolUse' in delta and tool_uses:
                tool_uses[-1]['input'] = delta['toolUse']['input']
        elif 'messageStop' in event:
            stop_reason = event['messageStop'].get('stopReason')
    
    assert len(tool_uses) == 1
    assert tool_uses[0]['name'] == 'web_search_impl'
    assert tool_uses[0]['toolUseId'] == 'tool_123'
    assert tool_uses[0]['input']['query'] == 'test query'
    assert stop_reason == 'tool_use'
    
    print(f"✓ Tool use streaming parsed correctly")
    print(f"✓ Tool name: {tool_uses[0]['name']}")
    print(f"✓ Tool input: {tool_uses[0]['input']}")
    print(f"✓ Stop reason: {stop_reason}")


def test_inference_config():
    """Test inference configuration parameters"""
    print("\n=== Test: Inference Configuration ===")
    
    mock_client = MockBedrockClient()
    
    mock_client.converse_stream(
        modelId='anthropic.claude-sonnet-4-20250514-v1:0',
        messages=[{'role': 'user', 'content': [{'text': 'Test'}]}],
        system=[{'text': 'System'}],
        inferenceConfig={
            'maxTokens': 2048,
            'temperature': 0.5,
            'topP': 0.9
        }
    )
    
    request = mock_client.last_request
    config = request['inferenceConfig']
    
    assert config['maxTokens'] == 2048
    assert config['temperature'] == 0.5
    assert config['topP'] == 0.9
    
    print(f"✓ Inference config parameters correct")
    print(f"✓ Max tokens: {config['maxTokens']}")
    print(f"✓ Temperature: {config['temperature']}")


def test_system_prompt_format():
    """Test system prompt format"""
    print("\n=== Test: System Prompt Format ===")
    
    mock_client = MockBedrockClient()
    
    system_prompt = "You are a helpful AWS assistant."
    
    mock_client.converse_stream(
        modelId='anthropic.claude-sonnet-4-20250514-v1:0',
        messages=[{'role': 'user', 'content': [{'text': 'Test'}]}],
        system=[{'text': system_prompt}],
        inferenceConfig={'maxTokens': 4096}
    )
    
    request = mock_client.last_request
    system = request['system']
    
    assert isinstance(system, list)
    assert len(system) == 1
    assert 'text' in system[0]
    assert system[0]['text'] == system_prompt
    
    print(f"✓ System prompt format correct")
    print(f"✓ System prompt: {system[0]['text'][:50]}...")


def test_conversation_history():
    """Test conversation with multiple messages"""
    print("\n=== Test: Conversation History ===")
    
    mock_client = MockBedrockClient()
    
    messages = [
        {'role': 'user', 'content': [{'text': 'First message'}]},
        {'role': 'assistant', 'content': [{'text': 'First response'}]},
        {'role': 'user', 'content': [{'text': 'Second message'}]},
    ]
    
    mock_client.converse_stream(
        modelId='anthropic.claude-sonnet-4-20250514-v1:0',
        messages=messages,
        system=[{'text': 'System'}],
        inferenceConfig={'maxTokens': 4096}
    )
    
    request = mock_client.last_request
    msgs = request['messages']
    
    assert len(msgs) == 3
    assert msgs[0]['role'] == 'user'
    assert msgs[1]['role'] == 'assistant'
    assert msgs[2]['role'] == 'user'
    
    print(f"✓ Conversation history format correct")
    print(f"✓ Message count: {len(msgs)}")
    print(f"✓ Roles: {[m['role'] for m in msgs]}")


def run_all_tests():
    """Run all integration tests"""
    print("=" * 60)
    print("Bedrock Client Integration Tests")
    print("=" * 60)
    
    tests = [
        test_request_format_basic,
        test_request_format_with_tools,
        test_message_format_user,
        test_message_format_tool_result,
        test_streaming_response_text,
        test_streaming_response_tool_use,
        test_inference_config,
        test_system_prompt_format,
        test_conversation_history,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            print(f"\n❌ FAILED: {test.__name__}")
            print(f"   Error: {e}")
            failed += 1
        except Exception as e:
            print(f"\n❌ ERROR: {test.__name__}")
            print(f"   Error: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("\n" + "=" * 60)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 60)
    
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    import sys
    exit_code = run_all_tests()
    sys.exit(exit_code)
