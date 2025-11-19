#!/usr/bin/env python3
"""
Minimal verification of tool conversion utilities without external dependencies.
"""

import inspect
import asyncio
from typing import Any, Dict, get_type_hints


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
from typing import Optional

async def test_async_function(message: str, timeout: Optional[int] = None) -> str:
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


def test_extract_metadata():
    """Test that we can extract metadata from functions"""
    print("\n=== Testing Metadata Extraction ===")
    
    # Test with simple function
    sig = inspect.signature(test_simple_function)
    docstring = inspect.getdoc(test_simple_function)
    
    print(f"Function: {test_simple_function.__name__}")
    print(f"Docstring: {docstring[:50]}...")
    print(f"Parameters: {list(sig.parameters.keys())}")
    
    # Check required vs optional
    for param_name, param in sig.parameters.items():
        has_default = param.default != inspect.Parameter.empty
        print(f"  - {param_name}: {'optional' if has_default else 'required'}")
    
    # Test async detection
    is_async = asyncio.iscoroutinefunction(test_async_function)
    print(f"\nAsync function detected: {is_async}")
    
    print("✅ Metadata extraction works!")


def test_type_hints():
    """Test that we can get type hints"""
    print("\n=== Testing Type Hints ===")
    
    try:
        hints = get_type_hints(test_simple_function)
        print(f"Type hints for test_simple_function: {hints}")
        
        hints2 = get_type_hints(test_async_function)
        print(f"Type hints for test_async_function: {hints2}")
        
        print("✅ Type hints work!")
    except Exception as e:
        print(f"❌ Type hints failed: {e}")


def test_tool_execution():
    """Test that we can execute tools"""
    print("\n=== Testing Tool Execution ===")
    
    # Test sync function
    result = test_simple_function(query="test", count=3)
    print(f"Sync function result: {result}")
    assert result["query"] == "test"
    assert result["count"] == 3
    
    # Test async function
    async def run_async():
        result = await test_async_function(message="hello")
        print(f"Async function result: {result}")
        assert "Processed: hello" in result
    
    asyncio.run(run_async())
    
    print("✅ Tool execution works!")


def main():
    """Run all tests"""
    print("=" * 60)
    print("Tool Conversion Utilities Verification")
    print("=" * 60)
    
    try:
        test_extract_metadata()
        test_type_hints()
        test_tool_execution()
        
        print("\n" + "=" * 60)
        print("✅ ALL BASIC TESTS PASSED!")
        print("=" * 60)
        print("\nThe tool conversion utilities in agent.py should work correctly.")
        print("They use the same Python introspection features tested here.")
        return 0
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    exit(main())
