import os
import logging
import inspect
import asyncio
import time
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, get_type_hints
from dotenv import load_dotenv
import boto3
from botocore.exceptions import ClientError
from prompt import SYSTEM_PROMPT
from tools import _get_memory_tools, web_search_impl

# Load environment variables from .env file
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

logger = logging.getLogger(__name__)

# Bedrock configuration
# Use inference profile ARN instead of direct model ID for on-demand throughput
MCP_REGION = os.getenv("MCP_REGION", "us-west-2")
MODEL_ID = f"us.anthropic.claude-sonnet-4-20250514-v1:0"

# Memory configuration
MEMORY_ID = os.getenv("MEMORY_ID")
if not MEMORY_ID:
    raise RuntimeError("Missing MEMORY_ID environment variable")


def _extract_tool_metadata(func: Callable) -> Dict[str, Any]:
    """
    Extract metadata from a Python function for tool conversion.
    
    Args:
        func: The function to extract metadata from
        
    Returns:
        Dictionary containing name, description, and parameters metadata
    """
    # Get function name
    name = func.__name__
    
    # Get docstring for description
    docstring = inspect.getdoc(func) or ""
    description = docstring.split('\n\n')[0].strip() if docstring else f"Function {name}"
    
    # Get function signature
    sig = inspect.signature(func)
    
    # Get type hints
    try:
        type_hints = get_type_hints(func)
    except Exception as e:
        logger.warning(f"Could not get type hints for {name}: {e}")
        type_hints = {}
    
    # Extract parameters
    parameters = {}
    required_params = []
    
    for param_name, param in sig.parameters.items():
        # Skip self, cls, and *args, **kwargs
        if param_name in ('self', 'cls') or param.kind in (
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD
        ):
            continue
        
        param_info = {}
        
        # Get type from type hints or annotation
        param_type = type_hints.get(param_name, param.annotation)
        
        # Parse parameter description from docstring
        param_description = ""
        if docstring:
            # Look for Args section in docstring
            args_section = False
            for line in docstring.split('\n'):
                line = line.strip()
                if line.startswith('Args:'):
                    args_section = True
                    continue
                elif line.startswith('Returns:') or line.startswith('Raises:'):
                    args_section = False
                    continue
                
                if args_section and line.startswith(f"{param_name}:"):
                    param_description = line.split(':', 1)[1].strip()
                    break
        
        param_info['description'] = param_description or f"Parameter {param_name}"
        
        # Determine if parameter is required (no default value)
        if param.default == inspect.Parameter.empty:
            required_params.append(param_name)
        else:
            param_info['default'] = param.default
        
        parameters[param_name] = {
            'info': param_info,
            'type': param_type,
            'annotation': param.annotation
        }
    
    return {
        'name': name,
        'description': description,
        'parameters': parameters,
        'required': required_params,
        'is_async': asyncio.iscoroutinefunction(func)
    }


def _python_type_to_json_schema(param_type: Any) -> Dict[str, Any]:
    """
    Map Python type to JSON schema type.
    
    Args:
        param_type: The Python type annotation
        
    Returns:
        Dictionary with JSON schema type information
    """
    # Handle string representations
    if param_type == inspect.Parameter.empty or param_type is None:
        return {"type": "string"}
    
    # Get the origin type for generic types (e.g., Optional, List)
    origin = getattr(param_type, '__origin__', None)
    
    # Handle Optional types
    if origin is type(None) or str(param_type).startswith('Optional'):
        # Extract the inner type from Optional[T]
        args = getattr(param_type, '__args__', ())
        if args:
            inner_type = args[0] if args[0] is not type(None) else (args[1] if len(args) > 1 else str)
            return _python_type_to_json_schema(inner_type)
        return {"type": "string"}
    
    # Handle Union types (including | syntax)
    if origin is type(None) or (hasattr(param_type, '__class__') and 'Union' in str(param_type.__class__)):
        args = getattr(param_type, '__args__', ())
        if args:
            # For Union types, use the first non-None type
            for arg in args:
                if arg is not type(None):
                    return _python_type_to_json_schema(arg)
        return {"type": "string"}
    
    # Map basic Python types to JSON schema types
    type_mapping = {
        str: {"type": "string"},
        int: {"type": "integer"},
        float: {"type": "number"},
        bool: {"type": "boolean"},
        list: {"type": "array"},
        dict: {"type": "object"},
    }
    
    # Check if it's a basic type
    if param_type in type_mapping:
        return type_mapping[param_type]
    
    # Check string representation for type hints
    type_str = str(param_type)
    if 'str' in type_str:
        return {"type": "string"}
    elif 'int' in type_str:
        return {"type": "integer"}
    elif 'float' in type_str:
        return {"type": "number"}
    elif 'bool' in type_str:
        return {"type": "boolean"}
    elif 'list' in type_str or 'List' in type_str:
        return {"type": "array"}
    elif 'dict' in type_str or 'Dict' in type_str:
        return {"type": "object"}
    
    # Default to string for unknown types
    return {"type": "string"}


def _convert_tools_to_bedrock_format(tools: List[Callable]) -> List[Dict[str, Any]]:
    """
    Convert Python function tools to Bedrock toolSpec format.
    
    Args:
        tools: List of Python functions to convert
        
    Returns:
        List of Bedrock tool specifications
    """
    bedrock_tools = []
    
    for tool in tools:
        try:
            # Extract metadata from the function
            metadata = _extract_tool_metadata(tool)
            
            # Build JSON schema for parameters
            properties = {}
            for param_name, param_data in metadata['parameters'].items():
                schema = _python_type_to_json_schema(param_data['type'])
                schema['description'] = param_data['info']['description']
                properties[param_name] = schema
            
            # Build the Bedrock toolSpec
            tool_spec = {
                "toolSpec": {
                    "name": metadata['name'],
                    "description": metadata['description'],
                    "inputSchema": {
                        "json": {
                            "type": "object",
                            "properties": properties,
                            "required": metadata['required']
                        }
                    }
                }
            }
            
            bedrock_tools.append(tool_spec)
            logger.info(f"Converted tool: {metadata['name']}")
            
        except Exception as e:
            logger.error(f"Failed to convert tool {getattr(tool, '__name__', 'unknown')}: {e}")
            continue
    
    return bedrock_tools


def _format_user_message(text: str) -> Dict[str, Any]:
    """
    Format a user message for Bedrock conversation.
    
    Args:
        text: The user's message text
        
    Returns:
        Dictionary in Bedrock message format
    """
    return {
        "role": "user",
        "content": [{"text": text}]
    }


def _format_assistant_text_message(text: str) -> Dict[str, Any]:
    """
    Format an assistant message with text for Bedrock conversation.
    
    Args:
        text: The assistant's response text
        
    Returns:
        Dictionary in Bedrock message format
    """
    return {
        "role": "assistant",
        "content": [{"text": text}]
    }


def _format_assistant_tool_use_message(tool_uses: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Format an assistant message with tool use blocks for Bedrock conversation.
    
    Args:
        tool_uses: List of tool use blocks from Bedrock response
        
    Returns:
        Dictionary in Bedrock message format
    """
    content = []
    for tool_use in tool_uses:
        content.append({"toolUse": tool_use})
    
    return {
        "role": "assistant",
        "content": content
    }


def _format_tool_result_message(tool_results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Format a user message with tool results for Bedrock conversation.
    
    Args:
        tool_results: List of tool result blocks
        
    Returns:
        Dictionary in Bedrock message format
    """
    content = []
    for tool_result in tool_results:
        content.append({
            "toolResult": {
                "toolUseId": tool_result["toolUseId"],
                "content": tool_result["content"]
            }
        })
    
    return {
        "role": "user",
        "content": content
    }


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
            logger.error(error_msg)
            return {
                "error": error_msg,
                "content": [{"text": error_msg}]
            }
        
        # Execute the tool (handle both sync and async)
        logger.info(f"Executing tool: {tool_name} with input: {tool_input}")
        
        if asyncio.iscoroutinefunction(tool_func):
            result = await tool_func(**tool_input)
        else:
            result = tool_func(**tool_input)
        
        logger.info(f"Tool {tool_name} executed successfully")
        
        # Format result in Bedrock tool_result format
        return {
            "content": [{"json": result}]
        }
        
    except TypeError as e:
        # Handle parameter mismatch errors
        error_msg = f"Invalid parameters for tool '{tool_name}': {str(e)}"
        logger.error(error_msg)
        return {
            "error": error_msg,
            "content": [{"text": error_msg}]
        }
    except Exception as e:
        # Handle general execution errors
        error_msg = f"Error executing tool '{tool_name}': {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {
            "error": error_msg,
            "content": [{"text": error_msg}]
        }


def create_agent(session_id: str, actor_id: str) -> Dict[str, Any]:
    """
    Create agent configuration for Bedrock-based agent.
    
    Args:
        session_id: Session identifier for memory context
        actor_id: Actor identifier for memory context
        
    Returns:
        Dictionary containing agent configuration including bedrock client,
        model ID, system prompt, and tools
    """
    memory_tools = _get_memory_tools(
        memory_id=MEMORY_ID, session_id=session_id, actor_id=actor_id
    )
    logger.info(f"Going to add memory tools: {memory_tools}")

    agent_tools = [web_search_impl] + memory_tools
    
    # Initialize boto3 bedrock-runtime client
    bedrock_client = boto3.client('bedrock-runtime', region_name=MCP_REGION)
    logger.info(f"Initialized Bedrock client for region: {MCP_REGION}")

    # Return agent configuration dictionary
    return {
        "name": "WebSearch_Agent",
        "model_id": MODEL_ID,
        "system_prompt": SYSTEM_PROMPT,
        "tools": agent_tools,
        "bedrock_client": bedrock_client
    }


async def _call_agent_stream(agent_config: Dict[str, Any], prompt: str, conversation_history: Optional[List[Dict[str, Any]]] = None):
    """
    Call agent using Bedrock converse_stream API with streaming.
    Yields streaming events and handles tool execution loop.
    
    Args:
        agent_config: Agent configuration dictionary with bedrock_client, model_id, system_prompt, and tools
        prompt: User's input prompt
        conversation_history: Optional list of previous conversation messages
        
    Yields:
        Streaming events with text deltas and final response
    """
    try:
        logger.info(f"📝 Calling Bedrock agent with prompt: {prompt[:100]}...")
        
        bedrock_client = agent_config["bedrock_client"]
        model_id = agent_config["model_id"]
        system_prompt = agent_config["system_prompt"]
        tools = agent_config["tools"]
        
        # Initialize conversation with history or empty list
        conversation = conversation_history.copy() if conversation_history else []
        
        # Add user message to conversation
        conversation.append(_format_user_message(prompt))
        
        # Convert tools to Bedrock format
        bedrock_tools = _convert_tools_to_bedrock_format(tools)
        logger.info(f"Converted {len(bedrock_tools)} tools to Bedrock format")
        
        # Accumulated response text
        accumulated_text = ""
        
        # Tool execution loop - continue until no more tool calls
        max_iterations = 10  # Prevent infinite loops
        iteration = 0
        
        while iteration < max_iterations:
            iteration += 1
            logger.info(f"🔄 Iteration {iteration}: Calling Bedrock converse_stream")
            
            # Prepare request parameters
            request_params = {
                "modelId": model_id,
                "messages": conversation,
                "system": [{"text": system_prompt}],
                "inferenceConfig": {
                    "maxTokens": 4096,
                    "temperature": 0.7
                }
            }
            
            # Add tools if available
            if bedrock_tools:
                request_params["toolConfig"] = {
                    "tools": bedrock_tools
                }
            
            # Call Bedrock converse_stream
            try:
                response = bedrock_client.converse_stream(**request_params)
                stream = response.get('stream')
                
                if not stream:
                    logger.error("No stream in Bedrock response")
                    yield {"error": "No stream in Bedrock response"}
                    return
                
                # Process streaming events
                current_text = ""
                tool_uses = []
                stop_reason = None
                
                for event in stream:
                    if 'messageStart' in event:
                        logger.debug("📨 Message start")
                        continue
                    
                    elif 'contentBlockStart' in event:
                        block_start = event['contentBlockStart']
                        logger.debug(f"📦 Content block start: {block_start}")
                        
                        # Check if this is a tool use block
                        if 'toolUse' in block_start.get('start', {}):
                            tool_use_start = block_start['start']['toolUse']
                            tool_uses.append({
                                'toolUseId': tool_use_start['toolUseId'],
                                'name': tool_use_start['name'],
                                'input': {}
                            })
                            logger.info(f"🔧 Tool use started: {tool_use_start['name']}")
                    
                    elif 'contentBlockDelta' in event:
                        delta = event['contentBlockDelta']['delta']
                        
                        # Handle text delta
                        if 'text' in delta:
                            text_delta = delta['text']
                            current_text += text_delta
                            accumulated_text += text_delta
                            
                            # Yield text delta for streaming
                            yield {
                                "type": "content_block_delta",
                                "delta": {"text": text_delta}
                            }
                        
                        # Handle tool input delta
                        elif 'toolUse' in delta:
                            tool_input = delta['toolUse']['input']
                            # Accumulate tool input (it comes as a JSON string)
                            if tool_uses:
                                current_tool = tool_uses[-1]
                                if not current_tool['input']:
                                    current_tool['input'] = tool_input
                                else:
                                    # Merge input if it comes in chunks (concatenate strings)
                                    if isinstance(current_tool['input'], str):
                                        current_tool['input'] += tool_input
                                    else:
                                        current_tool['input'] = tool_input
                    
                    elif 'contentBlockStop' in event:
                        logger.debug("📦 Content block stop")
                        continue
                    
                    elif 'messageStop' in event:
                        stop_reason = event['messageStop'].get('stopReason')
                        logger.info(f"🛑 Message stop: {stop_reason}")
                        break
                    
                    elif 'metadata' in event:
                        logger.debug(f"📊 Metadata: {event['metadata']}")
                        continue
                
                # Check if we have tool uses to execute
                if tool_uses and stop_reason == 'tool_use':
                    logger.info(f"🔧 Executing {len(tool_uses)} tools")
                    
                    # Parse tool inputs from JSON strings to dicts
                    for tool_use in tool_uses:
                        if isinstance(tool_use['input'], str):
                            try:
                                tool_use['input'] = json.loads(tool_use['input'])
                                logger.debug(f"Parsed tool input: {tool_use['input']}")
                            except json.JSONDecodeError as e:
                                logger.error(f"Failed to parse tool input JSON: {e}")
                                tool_use['input'] = {}
                    
                    # Add assistant message with tool uses to conversation
                    conversation.append(_format_assistant_tool_use_message(tool_uses))
                    
                    # Execute each tool and collect results
                    tool_results = []
                    for tool_use in tool_uses:
                        tool_name = tool_use['name']
                        tool_input = tool_use['input']
                        tool_use_id = tool_use['toolUseId']
                        
                        logger.info(f"🔧 Executing tool: {tool_name}")
                        
                        # Execute the tool
                        result = await _execute_tool(tool_name, tool_input, tools)
                        
                        # Add tool use ID to result
                        tool_results.append({
                            "toolUseId": tool_use_id,
                            "content": result.get("content", [{"text": "Tool execution completed"}])
                        })
                    
                    # Add tool results to conversation
                    conversation.append(_format_tool_result_message(tool_results))
                    
                    # Continue loop to get next response
                    continue
                
                elif stop_reason == 'end_turn':
                    # Normal completion - add assistant message if we have text
                    if current_text:
                        conversation.append(_format_assistant_text_message(current_text))
                    logger.info("✅ Agent streaming completed successfully")
                    break
                
                else:
                    # Other stop reasons (max_tokens, stop_sequence, etc.)
                    if current_text:
                        conversation.append(_format_assistant_text_message(current_text))
                    logger.info(f"✅ Agent streaming completed with stop_reason: {stop_reason}")
                    break
                    
            except ClientError as e:
                error_code = e.response['Error']['Code']
                error_message = e.response['Error']['Message']
                logger.error(f"❌ Bedrock API error: {error_code} - {error_message}")
                
                # Handle specific error types
                if error_code == 'ThrottlingException':
                    # Exponential backoff for throttling
                    wait_time = min(2 ** iteration, 32)  # Max 32 seconds
                    logger.warning(f"⏳ Throttled, waiting {wait_time}s before retry")
                    await asyncio.sleep(wait_time)
                    continue
                elif error_code in ['ModelErrorException', 'ValidationException', 'AccessDeniedException']:
                    yield {"error": f"{error_code}: {error_message}"}
                    return
                else:
                    yield {"error": f"Bedrock error: {error_message}"}
                    return
        
        # Return final accumulated response
        yield {
            "type": "final_response",
            "text": accumulated_text,
            "conversation": conversation
        }
        
    except Exception as e:
        logger.error(f"❌ Error running Bedrock agent: {str(e)}", exc_info=True)
        yield {"error": str(e)}


async def _call_agent(agent, prompt: str):
    """
    Call agent using the proper OpenAI Agents SDK Runner (non-streaming).
    For backward compatibility.
    """
    try:
        logger.info(f"📝 Calling agent with prompt: {prompt[:100]}...")
        logger.info(f"🤖 Agent type: {type(agent)}")
        logger.info(
            f"🤖 Agent name: {agent.name if hasattr(agent, 'name') else 'unknown'}"
        )

        # Use the proper OpenAI Agents SDK Runner
        runner = Runner()
        logger.info("🏃 Created Runner instance")

        result = await runner.run(agent, prompt)
        logger.info("✅ Agent execution completed")
        logger.info(f"📤 Result type: {type(result)}")
        logger.debug(f"📤 Result attributes: {dir(result)}")

        # Try to get the output in different ways
        output = None
        if hasattr(result, "final_output"):
            output = result.final_output
            logger.info(f"📤 Got final_output: {output[:200] if output else 'None'}...")
        elif hasattr(result, "output"):
            output = result.output
            logger.info(f"📤 Got output: {output[:200] if output else 'None'}...")
        elif hasattr(result, "text"):
            output = result.text
            logger.info(f"📤 Got text: {output[:200] if output else 'None'}...")
        else:
            output = str(result)
            logger.info(f"📤 Converted result to string: {output[:200]}...")

        return {"output": output}
    except Exception as e:
        logger.error(f"❌ Error running agent: {str(e)}", exc_info=True)
        return {"output": f"Error running agent: {str(e)}"}
