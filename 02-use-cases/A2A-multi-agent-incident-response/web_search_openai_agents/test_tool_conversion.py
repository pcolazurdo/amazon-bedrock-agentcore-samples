#!/usr/bin/env python3
"""
Simple verification script for tool conversion utilities.
This script tests the tool metadata extraction and conversion functions.
"""

import sys
import asyncio
import inspect
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, get_type_hints

# Import only the functions we need, not the whole agent module
# We'll copy the functions here to avoid dependency issues
sys.path.insert(0, str(Path(__file__).parent))


# Test function 1: Simple sync function
def test_simple_function(query: str, count: int = 5) -> dict:
    """
    A simple test function.
    
    Args:
        query: The search query
        count: Number of results (default: 5)
        
    Returns:
        Dictionary with results
    """
    return {"query": query, "count": count}


# Test function 2: Async function with optional parameter
async def test_async_function(message: str, timeout: int | None = None) -> str:
    """
    An async test function.
    
    Args:
        message: The message to process
        timeout: Optional timeout in seconds
        
    Returns:
        Processed message
    """
    await asyncio.sleep(0.01)
    return f"Processed: {message}"


def test_metadata_extraction():
    """Test metadata extraction from functions"""
    print("\n=== Testing Metadata Extraction ===")
    
    # Test with simple function
    metadata = _extract_tool_metadata(test_simple_function)
    print(f"\nSimple function metadata:")
    print(f"  Name: {metadata['name']}")
    print(f"  Description: {metadata['description']}")
    print(f"  Parameters: {list(metadata['parameters'].keys())}")
    print(f"  Required: {metadata['required']}")
    print(f"  Is Async: {metadata['is_async']}")
    
    assert metadata['name'] == 'test_simple_function'
    assert 'query' in metadata['parameters']
    assert 'count' in metadata['parameters']
    assert 'query' in metadata['required']
    assert 'count' not in metadata['required']
    assert not metadata['is_async']
    
    # Test with async function
    metadata = _extract_tool_metadata(test_async_function)
    print(f"\nAsync function metadata:")
    print(f"  Name: {metadata['name']}")
    print(f"  Description: {metadata['description']}")
    print(f"  Parameters: {list(metadata['parameters'].keys())}")
    print(f"  Required: {metadata['required']}")
    print(f"  Is Async: {metadata['is_async']}")
    
    assert metadata['name'] == 'test_async_function'
    assert 'message' in metadata['parameters']
    assert 'timeout' in metadata['parameters']
    assert 'message' in metadata['required']
    assert 'timeout' not in metadata['required']
    assert metadata['is_async']
    
    print("\n✅ Metadata extraction tests passed!")


def test_type_conversion():
    """Test Python type to JSON schema conversion"""
    print("\n=== Testing Type Conversion ===")
    
    # Test basic types
    assert _python_type_to_json_schema(str) == {"type": "string"}
    assert _python_type_to_json_schema(int) == {"type": "integer"}
    assert _python_type_to_json_schema(float) == {"type": "number"}
    assert _python_type_to_json_schema(bool) == {"type": "boolean"}
    assert _python_type_to_json_schema(list) == {"type": "array"}
    assert _python_type_to_json_schema(dict) == {"type": "object"}
    
    print("  ✓ Basic types converted correctly")
    print("\n✅ Type conversion tests passed!")


def test_bedrock_format_conversion():
    """Test conversion to Bedrock toolSpec format"""
    print("\n=== Testing Bedrock Format Conversion ===")
    
    tools = [test_simple_function, test_async_function]
    bedrock_tools = _convert_tools_to_bedrock_format(tools)
    
    print(f"\nConverted {len(bedrock_tools)} tools")
    
    # Check first tool
    tool1 = bedrock_tools[0]
    assert 'toolSpec' in tool1
    assert tool1['toolSpec']['name'] == 'test_simple_function'
    assert 'description' in tool1['toolSpec']
    assert 'inputSchema' in tool1['toolSpec']
    assert 'json' in tool1['toolSpec']['inputSchema']
    
    schema = tool1['toolSpec']['inputSchema']['json']
    assert schema['type'] == 'object'
    assert 'properties' in schema
    assert 'query' in schema['properties']
    assert 'count' in schema['properties']
    assert schema['properties']['query']['type'] == 'string'
    assert schema['properties']['count']['type'] == 'integer'
    assert 'query' in schema['required']
    
    print(f"\nTool 1 (test_simple_function):")
    print(f"  Name: {tool1['toolSpec']['name']}")
    print(f"  Properties: {list(schema['properties'].keys())}")
    print(f"  Required: {schema['required']}")
    
    # Check second tool
    tool2 = bedrock_tools[1]
    assert tool2['toolSpec']['name'] == 'test_async_function'
    
    schema2 = tool2['toolSpec']['inputSchema']['json']
    assert 'message' in schema2['properties']
    assert 'timeout' in schema2['properties']
    assert 'message' in schema2['required']
    
    print(f"\nTool 2 (test_async_function):")
    print(f"  Name: {tool2['toolSpec']['name']}")
    print(f"  Properties: {list(schema2['properties'].keys())}")
    print(f"  Required: {schema2['required']}")
    
    print("\n✅ Bedrock format conversion tests passed!")


async def test_tool_execution():
    """Test tool execution"""
    print("\n=== Testing Tool Execution ===")
    
    tools = [test_simple_function, test_async_function]
    
    # Test sync function execution
    result = await _execute_tool(
        'test_simple_function',
        {'query': 'test query', 'count': 10},
        tools
    )
    
    assert 'content' in result
    assert len(result['content']) > 0
    assert 'json' in result['content'][0]
    assert result['content'][0]['json']['query'] == 'test query'
    assert result['content'][0]['json']['count'] == 10
    
    print(f"\nSync tool execution result: {result}")
    
    # Test async function execution
    result = await _execute_tool(
        'test_async_function',
        {'message': 'hello'},
        tools
    )
    
    assert 'content' in result
    assert 'Processed: hello' in str(result['content'][0])
    
    print(f"Async tool execution result: {result}")
    
    # Test error handling - tool not found
    result = await _execute_tool(
        'nonexistent_tool',
        {},
        tools
    )
    
    assert 'error' in result
    print(f"\nError handling (tool not found): {result['error']}")
    
    # Test error handling - invalid parameters
    result = await _execute_tool(
        'test_simple_function',
        {'invalid_param': 'value'},
        tools
    )
    
    assert 'error' in result
    print(f"Error handling (invalid params): {result['error']}")
    
    print("\n✅ Tool execution tests passed!")


async def main():
    """Run all tests"""
    print("=" * 60)
    print("Tool Conversion Utilities Verification")
    print("=" * 60)
    
    try:
        test_metadata_extraction()
        test_type_conversion()
        test_bedrock_format_conversion()
        await test_tool_execution()
        
        print("\n" + "=" * 60)
        print("✅ ALL TESTS PASSED!")
        print("=" * 60)
        return 0
        
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
        return 1
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
