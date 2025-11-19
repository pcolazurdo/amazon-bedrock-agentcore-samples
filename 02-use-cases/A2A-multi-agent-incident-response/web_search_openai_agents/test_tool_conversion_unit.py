#!/usr/bin/env python3
"""
Unit tests for tool conversion utilities.
Tests _convert_tools_to_bedrock_format() with various tool types.
"""

import os
import sys
import asyncio
from pathlib import Path
from typing import Optional

# Set required environment variables before importing
os.environ['MCP_REGION'] = 'us-west-2'
os.environ['MEMORY_ID'] = 'test-memory-id'
os.environ['TAVILY_API_KEY'] = 'test-tavily-key'

# Add parent directory to path to import agent module
sys.path.insert(0, str(Path(__file__).parent))

from agent import (
    _extract_tool_metadata,
    _python_type_to_json_schema,
    _convert_tools_to_bedrock_format
)


# Test functions with various parameter types
def simple_string_function(query: str) -> dict:
    """
    A simple function with string parameter.
    
    Args:
        query: The search query
        
    Returns:
        Dictionary with results
    """
    return {"query": query}


def multiple_params_function(name: str, age: int, score: float, active: bool) -> dict:
    """
    Function with multiple parameter types.
    
    Args:
        name: Person's name
        age: Person's age
        score: Person's score
        active: Whether person is active
        
    Returns:
        Dictionary with person data
    """
    return {"name": name, "age": age, "score": score, "active": active}


def optional_params_function(required: str, optional: int = 10, nullable: Optional[str] = None) -> dict:
    """
    Function with optional parameters.
    
    Args:
        required: Required parameter
        optional: Optional parameter with default
        nullable: Optional nullable parameter
        
    Returns:
        Dictionary with parameters
    """
    return {"required": required, "optional": optional, "nullable": nullable}


def list_and_dict_function(items: list, metadata: dict) -> dict:
    """
    Function with list and dict parameters.
    
    Args:
        items: List of items
        metadata: Metadata dictionary
        
    Returns:
        Dictionary with data
    """
    return {"items": items, "metadata": metadata}


async def async_function(message: str, timeout: int = 30) -> str:
    """
    Async function for testing.
    
    Args:
        message: Message to process
        timeout: Timeout in seconds
        
    Returns:
        Processed message
    """
    await asyncio.sleep(0.001)
    return f"Processed: {message}"


def test_simple_string_conversion():
    """Test conversion of function with simple string parameter"""
    print("\n=== Test: Simple String Parameter ===")
    
    tools = [simple_string_function]
    bedrock_tools = _convert_tools_to_bedrock_format(tools)
    
    assert len(bedrock_tools) == 1
    tool_spec = bedrock_tools[0]['toolSpec']
    
    assert tool_spec['name'] == 'simple_string_function'
    assert 'description' in tool_spec
    
    schema = tool_spec['inputSchema']['json']
    assert schema['type'] == 'object'
    assert 'query' in schema['properties']
    assert schema['properties']['query']['type'] == 'string'
    assert schema['required'] == ['query']
    
    print(f"✓ Tool name: {tool_spec['name']}")
    print(f"✓ Properties: {list(schema['properties'].keys())}")
    print(f"✓ Required: {schema['required']}")


def test_multiple_parameter_types():
    """Test conversion with multiple parameter types (str, int, float, bool)"""
    print("\n=== Test: Multiple Parameter Types ===")
    
    tools = [multiple_params_function]
    bedrock_tools = _convert_tools_to_bedrock_format(tools)
    
    assert len(bedrock_tools) == 1
    schema = bedrock_tools[0]['toolSpec']['inputSchema']['json']
    
    # Check all parameters are present
    assert 'name' in schema['properties']
    assert 'age' in schema['properties']
    assert 'score' in schema['properties']
    assert 'active' in schema['properties']
    
    # Check types are correctly mapped
    assert schema['properties']['name']['type'] == 'string'
    assert schema['properties']['age']['type'] == 'integer'
    assert schema['properties']['score']['type'] == 'number'
    assert schema['properties']['active']['type'] == 'boolean'
    
    # All parameters should be required (no defaults)
    assert set(schema['required']) == {'name', 'age', 'score', 'active'}
    
    print(f"✓ String type: {schema['properties']['name']['type']}")
    print(f"✓ Integer type: {schema['properties']['age']['type']}")
    print(f"✓ Float type: {schema['properties']['score']['type']}")
    print(f"✓ Boolean type: {schema['properties']['active']['type']}")


def test_optional_parameters():
    """Test handling of optional parameters with defaults"""
    print("\n=== Test: Optional Parameters ===")
    
    tools = [optional_params_function]
    bedrock_tools = _convert_tools_to_bedrock_format(tools)
    
    assert len(bedrock_tools) == 1
    schema = bedrock_tools[0]['toolSpec']['inputSchema']['json']
    
    # Check all parameters are present
    assert 'required' in schema['properties']
    assert 'optional' in schema['properties']
    assert 'nullable' in schema['properties']
    
    # Only 'required' should be in required list
    assert schema['required'] == ['required']
    
    # Optional parameters should not be in required list
    assert 'optional' not in schema['required']
    assert 'nullable' not in schema['required']
    
    # Check Optional[str] is converted to string type
    assert schema['properties']['nullable']['type'] == 'string'
    
    print(f"✓ Required params: {schema['required']}")
    print(f"✓ Optional param 'optional' not required: {'optional' not in schema['required']}")
    print(f"✓ Optional param 'nullable' not required: {'nullable' not in schema['required']}")


def test_list_and_dict_types():
    """Test conversion of list and dict parameter types"""
    print("\n=== Test: List and Dict Types ===")
    
    tools = [list_and_dict_function]
    bedrock_tools = _convert_tools_to_bedrock_format(tools)
    
    assert len(bedrock_tools) == 1
    schema = bedrock_tools[0]['toolSpec']['inputSchema']['json']
    
    # Check list and dict types
    assert 'items' in schema['properties']
    assert 'metadata' in schema['properties']
    assert schema['properties']['items']['type'] == 'array'
    assert schema['properties']['metadata']['type'] == 'object'
    
    print(f"✓ List type: {schema['properties']['items']['type']}")
    print(f"✓ Dict type: {schema['properties']['metadata']['type']}")


def test_async_function_conversion():
    """Test conversion of async functions"""
    print("\n=== Test: Async Function ===")
    
    tools = [async_function]
    bedrock_tools = _convert_tools_to_bedrock_format(tools)
    
    assert len(bedrock_tools) == 1
    tool_spec = bedrock_tools[0]['toolSpec']
    
    assert tool_spec['name'] == 'async_function'
    
    schema = tool_spec['inputSchema']['json']
    assert 'message' in schema['properties']
    assert 'timeout' in schema['properties']
    assert schema['required'] == ['message']
    
    print(f"✓ Async function converted: {tool_spec['name']}")
    print(f"✓ Required params: {schema['required']}")


def test_multiple_tools_conversion():
    """Test conversion of multiple tools at once"""
    print("\n=== Test: Multiple Tools ===")
    
    tools = [
        simple_string_function,
        multiple_params_function,
        optional_params_function
    ]
    bedrock_tools = _convert_tools_to_bedrock_format(tools)
    
    assert len(bedrock_tools) == 3
    
    # Check all tools are present
    tool_names = [t['toolSpec']['name'] for t in bedrock_tools]
    assert 'simple_string_function' in tool_names
    assert 'multiple_params_function' in tool_names
    assert 'optional_params_function' in tool_names
    
    print(f"✓ Converted {len(bedrock_tools)} tools")
    print(f"✓ Tool names: {tool_names}")


def test_parameter_descriptions():
    """Test that parameter descriptions are extracted from docstrings"""
    print("\n=== Test: Parameter Descriptions ===")
    
    tools = [multiple_params_function]
    bedrock_tools = _convert_tools_to_bedrock_format(tools)
    
    schema = bedrock_tools[0]['toolSpec']['inputSchema']['json']
    
    # Check descriptions are present
    assert 'description' in schema['properties']['name']
    assert 'description' in schema['properties']['age']
    assert "Person's name" in schema['properties']['name']['description']
    assert "Person's age" in schema['properties']['age']['description']
    
    print(f"✓ Name description: {schema['properties']['name']['description']}")
    print(f"✓ Age description: {schema['properties']['age']['description']}")


def run_all_tests():
    """Run all unit tests"""
    print("=" * 60)
    print("Tool Conversion Unit Tests")
    print("=" * 60)
    
    tests = [
        test_simple_string_conversion,
        test_multiple_parameter_types,
        test_optional_parameters,
        test_list_and_dict_types,
        test_async_function_conversion,
        test_multiple_tools_conversion,
        test_parameter_descriptions,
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
    exit_code = run_all_tests()
    sys.exit(exit_code)
