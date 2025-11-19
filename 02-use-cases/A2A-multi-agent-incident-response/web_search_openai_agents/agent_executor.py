import logging

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import (
    InternalError,
    InvalidParamsError,
    Part,
    TaskState,
    TextPart,
)
from a2a.utils import new_agent_text_message, new_task
from a2a.utils.errors import ServerError

from agent import _call_agent_stream, create_agent

logger = logging.getLogger(__name__)


class WebSearchAgentExecutor(AgentExecutor):
    """
    Agent executor that wraps the Bedrock-based web search agent
    for A2A server compatibility
    """

    def __init__(self):
        """Initialize the executor"""
        self._agent_configs = {}  # Store agent configs per session
        self._active_tasks = {}
        logger.info("WebSearchAgentExecutor initialized")

    async def _get_agent_config(self, session_id: str, actor_id: str):
        """Lazily initialize and return the agent configuration"""
        # Use session_id as key to maintain separate configs per session
        config_key = f"{session_id}:{actor_id}"
        
        if config_key not in self._agent_configs:
            logger.info(f"Creating web search agent config for session {session_id}...")
            self._agent_configs[config_key] = create_agent(session_id=session_id, actor_id=actor_id)
            logger.info("Web search agent config created successfully")
        
        return self._agent_configs[config_key]

    async def _execute_streaming(
        self, agent_config: dict, user_message: str, updater: TaskUpdater, task_id: str
    ) -> None:
        """Execute agent with streaming and update task status incrementally."""
        accumulated_text = ""

        try:
            async for stream_event in _call_agent_stream(agent_config, user_message):
                # Check if task was cancelled
                if not self._active_tasks.get(task_id, False):
                    logger.info(f"Task {task_id} was cancelled during streaming")
                    return

                # Handle error events
                if "error" in stream_event:
                    error_msg = stream_event["error"]
                    logger.error(f"Error in stream: {error_msg}")
                    raise Exception(error_msg)

                # Handle Bedrock streaming events
                event_type = stream_event.get("type")
                
                if event_type == "content_block_delta":
                    # Extract text delta from Bedrock contentBlockDelta event
                    delta = stream_event.get("delta", {})
                    text_chunk = delta.get("text", "")
                    
                    if text_chunk:
                        accumulated_text += text_chunk
                        logger.debug(f"Text delta: {text_chunk}")
                        
                        # Send incremental update with accumulated text
                        await updater.update_status(
                            TaskState.working,
                            new_agent_text_message(
                                accumulated_text,
                                updater.context_id,
                                updater.task_id,
                            ),
                        )
                
                elif event_type == "final_response":
                    # Final response event from Bedrock agent
                    final_text = stream_event.get("text", "")
                    if final_text:
                        accumulated_text = final_text
                    logger.info("Received final response from Bedrock agent")
                
                else:
                    # Log other event types for debugging
                    logger.debug(f"Received event type: {event_type}")

            # Add final result as artifact
            if accumulated_text:
                await updater.add_artifact(
                    [Part(root=TextPart(text=accumulated_text))],
                    name="agent_response",
                )

            await updater.complete()

        except Exception as e:
            logger.error(f"Error in streaming execution: {e}", exc_info=True)
            raise

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """
        Execute the agent's logic for a given request context.
        """
        # Extract session and actor IDs from headers
        session_id = None
        # TODO: Remove Actor Id
        actor_id = "Actor1"  # Default actor ID

        if context.call_context:
            headers = context.call_context.state.get("headers", {})
            session_id = headers.get("x-amzn-bedrock-agentcore-runtime-session-id")
            actor_id = headers.get("x-amzn-bedrock-agentcore-runtime-user-id", actor_id)
        
        # Generate a default session ID for testing scenarios (e.g., A2A Inspector)
        if not session_id:
            import uuid
            session_id = f"test-session-{uuid.uuid4()}"
            logger.warning(f"No session ID provided, using generated session ID: {session_id}")

        # Get or create task
        task = context.current_task
        if not task:
            logger.info("No current task, creating new task")
            task = new_task(context.message)  # type: ignore
            await event_queue.enqueue_event(task)

        updater = TaskUpdater(event_queue, task.id, task.context_id)
        task_id = context.task_id

        try:
            logger.info(f"Executing task {task.id}")

            # Extract user input
            user_message = context.get_user_input()
            if not user_message:
                logger.error("No user message found in context")
                raise ServerError(error=InvalidParamsError())

            logger.info(f"User message: '{user_message}'")

            # Get the agent configuration
            agent_config = await self._get_agent_config(session_id=session_id, actor_id=actor_id)

            # Mark task as active
            self._active_tasks[task_id] = True

            # Stream the agent response
            logger.info("Calling agent with streaming...")
            await self._execute_streaming(agent_config, user_message, updater, task_id)

            logger.info(f"Task {task_id} completed successfully")

        except ServerError:
            # Re-raise ServerError as-is
            raise
        except Exception as e:
            logger.error(f"Error executing task {task_id}: {e}", exc_info=True)
            raise ServerError(error=InternalError()) from e
        finally:
            # Clean up task from active tasks
            self._active_tasks.pop(task_id, None)

    async def cancel(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """
        Request the agent to cancel an ongoing task.
        """
        task_id = context.task_id
        logger.info(f"Cancelling task {task_id}")

        try:
            # Mark task as cancelled
            self._active_tasks[task_id] = False

            task = context.current_task
            if task:
                updater = TaskUpdater(event_queue, task.id, task.context_id)
                await updater.cancel()
                logger.info(f"Task {task_id} cancelled successfully")
            else:
                logger.warning(f"No task found for task_id {task_id}")

        except Exception as e:
            logger.error(f"Error cancelling task {task_id}: {e}", exc_info=True)
            raise ServerError(error=InternalError()) from e
