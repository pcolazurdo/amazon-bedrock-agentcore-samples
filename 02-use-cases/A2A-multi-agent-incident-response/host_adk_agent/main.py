import logging
from dotenv import load_dotenv
from google.adk.sessions import InMemorySessionService
from google.adk.runners import Runner
from google.genai import types
from bedrock_agentcore import BedrockAgentCoreApp

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Load environment variables from .env file
load_dotenv()

APP_NAME = "HostAgentA2A"

app = BedrockAgentCoreApp()

session_service = InMemorySessionService()

root_agent = None


@app.entrypoint
async def call_agent(payload: dict, context):
    global root_agent

    session_id = context.session_id
    logger.info(f"Received request with session_id: {session_id}")
    logger.info(f"Payload: {payload}")
    logger.info(f"Context attributes: {dir(context)}")

    # actor_id = request_headers["x-amzn-bedrock-agentCore-runtime-custom-actor"]

    # if not actor_id:
    #     raise Exception("Actor id is not is not set")
    # TODO: Actor Id
    # Ensure session exists before running
    actor_id = "Actor1"

    if not session_id:
        raise Exception("Context session_id is not set")

    if not root_agent:
        # Import agent creation inside entrypoint so workload identity is available
        from agent import get_agent_and_card

        logger.info("Initializing root agent and resolving agent cards...")
        # Create root agent once - LazyClientFactory creates fresh httpx clients
        # on each A2A invocation in the current event loop context
        try:
            root_agent, agents_cards = await get_agent_and_card(
                session_id=session_id, actor_id=actor_id
            )
            logger.info(
                f"Successfully initialized root agent. Agent cards: {list(agents_cards.keys())}"
            )
            logger.info(f"Agent cards structure: {agents_cards}")
        except Exception as e:
            logger.error(f"Failed to initialize root agent: {e}", exc_info=True)
            import traceback
            logger.error(f"Initialization traceback: {traceback.format_exc()}")
            raise

        logger.info(f"About to yield agents_cards")
        try:
            yield agents_cards
            logger.info(f"Successfully yielded agents_cards")
        except Exception as yield_error:
            logger.error(f"Error yielding agents_cards: {yield_error}", exc_info=True)
            raise

    query = payload.get("prompt")
    logger.info(f"Processing query: {query}")
    logger.info(f"Payload keys: {list(payload.keys())}")

    if not query:
        logger.error(f"Missing 'prompt' in payload. Payload: {payload}")
        raise KeyError("'prompt' field is required in payload")

    logger.info(f"Getting session for app_name={APP_NAME}, user_id={actor_id}, session_id={session_id}")
    in_memory_session = session_service.get_session_sync(
        app_name=APP_NAME, user_id=actor_id, session_id=session_id
    )

    if not in_memory_session:
        # Session doesn't exist, create it
        logger.info(f"Session not found, creating new session")
        _ = session_service.create_session_sync(
            app_name=APP_NAME, user_id=actor_id, session_id=session_id
        )
        logger.info(f"Session created successfully")
    else:
        logger.info(f"Using existing session")

    logger.info(f"Creating runner for agent")
    runner = Runner(
        agent=root_agent, app_name=APP_NAME, session_service=session_service
    )

    content = types.Content(role="user", parts=[types.Part(text=query)])
    logger.info(f"Starting agent execution with query: {query}")

    # Use async run to properly maintain event loop across invocations
    try:
        event_count = 0
        async for event in runner.run_async(
            user_id=actor_id, session_id=session_id, new_message=content
        ):
            event_count += 1
            logger.info(f"Event {event_count}: {type(event).__name__}")
            
            # Convert Google ADK event to serializable format
            try:
                # Check if this is a GenerateContentResponse from Google ADK
                if hasattr(event, 'model_dump'):
                    # Pydantic model - use model_dump
                    serializable_event = event.model_dump(exclude_none=True)
                    logger.info(f"Event {event_count} serialized via model_dump")
                elif hasattr(event, '__dict__'):
                    # Regular object with __dict__
                    serializable_event = {
                        k: v for k, v in event.__dict__.items() 
                        if not k.startswith('_')
                    }
                    logger.info(f"Event {event_count} serialized via __dict__")
                else:
                    # Fallback - try to convert to dict or use as-is
                    serializable_event = dict(event) if hasattr(event, '__iter__') else event
                    logger.info(f"Event {event_count} serialized via fallback")
                
                # Verify it's JSON serializable
                import json
                json.dumps(serializable_event, default=str)
                logger.info(f"Event {event_count} verified JSON serializable")
                
                yield serializable_event
            except Exception as serialize_error:
                logger.error(f"Event {event_count} serialization failed: {serialize_error}")
                logger.error(f"Event type: {type(event)}, Event: {event}")
                # Yield a simplified version
                yield {
                    "content": {"parts": [{"text": str(event)}]},
                    "role": "model"
                }
        logger.info(f"Agent execution completed successfully. Total events: {event_count}")
    except Exception as e:
        logger.error(f"Error during agent execution: {e}", exc_info=True)
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        # Yield error event in a format the frontend can understand
        yield {
            "error": str(e),
            "error_type": type(e).__name__,
            "message": "An error occurred during agent execution",
            "traceback": traceback.format_exc(),
        }


if __name__ == "__main__":
    app.run()  # Ready to run on Bedrock AgentCore
