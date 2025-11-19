#!/usr/bin/env python3
"""
Unit tests for tool execution.
Tests _execute_tool() with mock tools, async/sync handling, and error handling.
"""

import asyncio
from typing import Dict, Any, List, Callable


async def _execute_tool(
    tool_name: str,
    tool_input: Dict[str, Any],
    tools: List[Callable]
) -> Dict[str, Any]:
    """
    Execute a tool by name with given input.
    
    Args:
        tool_name: Name of the tool to execute
        tool_input: Dictionary of input parameters
        tools: List of available tool functions
        
    Returns:
        Dictionary with tool result in Bedrock format
    """
    try:
        # Find the tool function by name
        tool_func = None
        for tool in tools:
            if tool.__name__ == tool_name:
                tool_func = tool
                break
        
        if tool_func is None:
            error_msg = f"Tool '{tool_name}' not found"
            return {
                "error": error_msg,
                "content": [{"text": error_msg}]
            }
        
        # Execute the tool (handle both sync and async)
        if asyncio.iscoroutinefunction(tool_func):
            result = await tool_func(**tool_input)
        else:
            result = tool_func(**tool_input)
        
        # Format result in Bedrock tool_result format
        return {
            "content": [{"json": result}]
        }
        
    except TypeError as e:
        # Handle parameter mismatch errors
        error_msg = f"Invalid parameters for tool '{tool_name}': {str(e)}"
        return {
            "error": error_msg,
            "content": [{"text": error_msg}]
        }
    except Exception as e:
        # Handle general execution errors
        error_msg = f"Error executing tool '{tool_name}': {str(e)}"
        return {
            "error": error_msg,
            "content": [{"text": error_msg}]
        }


# Mock tools for testing
def sync_tool(query: str, count: int = 5) -> dict:
    """
    A synchronous mock tool.
    
    Args:
        query: Search query
        count: Number of results
        
    Returns:
        Dictionary with results
    """
    return {
        "query": query,
        "count": count,
        "results": [f"result_{i}" for i in range(count)]
    }


async def async_tool(message: str, delay: float = 0.001) -> dict:
    """
    An asynchronous mock tool.
    
    Args:
        message: Message to process
        delay: Delay in seconds
        
    Returns:
        Dictionary with processed message
    """
    await asyncio.sleep(delay)
    return {
        "message": message,
        "processed": True,
        "length": len(message)
    }


def tool_with_error(should_fail: bool = False) -> dict:
    """
    A tool that can raise an error.
    
    Args:
        should_fail: Whether to raise an error
        
    Returns:
        Dictionary with status
    """
    if should_fail:
        raise ValueError("Intentional error for testing")
    return {"status": "success"}


def tool_with_required_params(name: str, age: int) -> dict:
    """
    A tool with required parameters.
    
    Args:
        name: Person's name
        age: Person's age
        
    Returns:
        Dictionary with person data
    """
    return {"name": name, "age": age}


async def test_sync_tool_execution():
    """Test execution of synchronous tools"""
    print("\n=== Test: Sync Tool Execution ===")
    
    tools = [sync_tool]
    
    # Test with all parameters
    result = await _execute_tool(
        'sync_tool',
        {'query': 'test query', 'count': 3},
        tools
    )
    
    assert 'content' in result
    assert 'error' not in result
    assert len(result['content']) > 0
    assert 'json' in result['content'][0]
    
    json_result = result['content'][0]['json']
    assert json_result['query'] == 'test query'
    assert json_result['count'] == 3
    assert len(json_result['results']) == 3
    
    print(f"✓ Sync tool executed successfully")
    print(f"✓ Result: {json_result}")
    
    # Test with default parameter
    result = await _execute_tool(
        'sync_tool',
        {'query': 'another query'},
        tools
    )
    
    json_result = result['content'][0]['json']
    assert json_result['count'] == 5  # Default value
    
    print(f"✓ Default parameter handled correctly: count={json_result['count']}")


async def test_async_tool_execution():
    """Test execution of asynchronous tools"""
    print("\n=== Test: Async Tool Execution ===")
    
    tools = [async_tool]
    
    # Test async tool execution
    result = await _execute_tool(
        'async_tool',
        {'message': 'hello world'},
        tools
    )
    
    assert 'content' in result
    assert 'error' not in result
    
    json_result = result['content'][0]['json']
    assert json_result['message'] == 'hello world'
    assert json_result['processed'] is True
    assert json_result['length'] == 11
    
    print(f"✓ Async tool executed successfully")
    print(f"✓ Result: {json_result}")


async def test_tool_not_found():
    """Test error handling when tool is not found"""
    print("\n=== Test: Tool Not Found ===")
    
    tools = [sync_tool, async_tool]
    
    result = await _execute_tool(
        'nonexistent_tool',
        {},
        tools
    )
    
    assert 'error' in result
    assert 'content' in result
    assert "not found" in result['error'].lower()
    
    print(f"✓ Tool not found error handled correctly")
    print(f"✓ Error message: {result['error']}")


async def test_invalid_parameters():
    """Test error handling for invalid parameters"""
    print("\n=== Test: Invalid Parameters ===")
    
    tools = [tool_with_required_params]
    
    # Test missing required parameter
    result = await _execute_tool(
        'tool_with_required_params',
        {'name': 'John'},  # Missing 'age'
        tools
    )
    
    assert 'error' in result
    assert 'Invalid parameters' in result['error']
    
    print(f"✓ Missing parameter error handled correctly")
    print(f"✓ Error message: {result['error']}")
    
    # Test wrong parameter name
    result = await _execute_tool(
        'tool_with_required_params',
        {'name': 'John', 'wrong_param': 30},
        tools
    )
    
    assert 'error' in result
    
    print(f"✓ Wrong parameter error handled correctly")


async def test_tool_execution_error():
    """Test error handling for tool execution failures"""
    print("\n=== Test: Tool Execution Error ===")
    
    tools = [tool_with_error]
    
    # Test tool that raises an error
    result = await _execute_tool(
        'tool_with_error',
        {'should_fail': True},
        tools
    )
    
    assert 'error' in result
    assert 'Error executing tool' in result['error']
    assert 'Intentional error' in result['error']
    
    print(f"✓ Tool execution error handled correctly")
    print(f"✓ Error message: {result['error']}")
    
    # Test tool that succeeds
    result = await _execute_tool(
        'tool_with_error',
        {'should_fail': False},
        tools
    )
    
    assert 'error' not in result
    assert result['content'][0]['json']['status'] == 'success'
    
    print(f"✓ Tool execution success handled correctly")


async def test_multiple_tools():
    """Test execution with multiple tools available"""
    print("\n=== Test: Multiple Tools ===")
    
    tools = [sync_tool, async_tool, tool_with_error]
    
    # Execute each tool
    result1 = await _execute_tool('sync_tool', {'query': 'test'}, tools)
    result2 = await _execute_tool('async_tool', {'message': 'test'}, tools)
    result3 = await _execute_tool('tool_with_error', {'should_fail': False}, tools)
    
    assert 'error' not in result1
    assert 'error' not in result2
    assert 'error' not in result3
    
    print(f"✓ All tools executed successfully from list of {len(tools)} tools")


async def test_result_format():
    """Test that results are in correct Bedrock format"""
    print("\n=== Test: Result Format ===")
    
    tools = [sync_tool]
    
    result = await _execute_tool(
        'sync_tool',
        {'query': 'test'},
        tools
    )
    
    # Check Bedrock tool_result format
    assert 'content' in result
    assert isinstance(result['content'], list)
    assert len(result['content']) > 0
    assert 'json' in result['content'][0]
    assert isinstance(result['content'][0]['json'], dict)
    
    print(f"✓ Result format matches Bedrock tool_result format")
    print(f"✓ Content structure: {list(result.keys())}")


async def test_empty_tool_list():
    """Test execution with empty tool list"""
    print("\n=== Test: Empty Tool List ===")
    
    tools = []
    
    result = await _execute_tool(
        'any_tool',
        {},
        tools
    )
    
    assert 'error' in result
    assert 'not found' in result['error'].lower()
    
    print(f"✓ Empty tool list handled correctly")


async def run_all_tests():
    """Run all unit tests"""
    print("=" * 60)
    print("Tool Execution Unit Tests")
    print("=" * 60)
    
    tests = [
        test_sync_tool_execution,
        test_async_tool_execution,
        test_tool_not_found,
        test_invalid_parameters,
        test_tool_execution_error,
        test_multiple_tools,
        test_result_format,
        test_empty_tool_list,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            await test()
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
    exit_code = asyncio.run(run_all_tests())
    sys.exit(exit_code)
