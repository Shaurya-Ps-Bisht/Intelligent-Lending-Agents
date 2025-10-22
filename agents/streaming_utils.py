"""
Reusable streaming utilities for agent-to-agent communication
"""
import asyncio
import json
from typing import AsyncGenerator, Dict, Any
from datetime import datetime, timezone


class AgentStreamer:
    """Utility class for streaming sub-agent output with structured JSON format"""
    
    def __init__(self, queue):
        self.queue = queue
    
    def _get_timestamp(self) -> str:
        """Get current timestamp in ISO format"""
        return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    
    async def _send_json_event(self, event_type: str, agent: str, data: str = None):
        """Send a structured JSON event to the queue"""
        event = {
            "type": event_type,
            "agent": agent,
            "timestamp": self._get_timestamp()
        }
        if data is not None:
            event["data"] = data
        
        json_line = json.dumps(event, separators=(',', ':'))
        await self.queue.put(("sub-agent", json_line))
    
    async def stream_agent_with_prefix(self, agent, prompt: str, prefix: str, max_retries: int = 3) -> str:
        """
        Stream a sub-agent's output with structured JSON format and automatic retry on failures
        
        Args:
            agent: The agent to stream from
            prompt: The prompt to send to the agent
            prefix: The prefix to add to streamed chunks (e.g., "VALIDATION", "CREDIT_RISK")
            max_retries: Maximum number of retry attempts
            
        Returns:
            Full response string from the agent
        """
        for attempt in range(max_retries + 1):
            try:
                # Send agent start event (only on first attempt)
                if attempt == 0:
                    await self._send_json_event("agent_start", prefix)
                else:
                    # Send retry notification
                    await self._send_json_event("agent_chunk", prefix, f"\n[Retrying {prefix} agent - attempt {attempt + 1}]\n")
                
                full_response = ""
                
                async for event in agent.stream_async(prompt):
                    if "data" in event:
                        chunk = event["data"]
                        full_response += chunk
                        
                        # Send every chunk immediately - no buffering
                        await self._send_json_event("agent_chunk", prefix, chunk)
                
                # If we get here, the streaming completed successfully
                await self._send_json_event("agent_end", prefix)
                return full_response
                
            except Exception as e:
                error_msg = str(e).lower()
                
                # Check if it's a retryable error
                if any(keyword in error_msg for keyword in [
                    "response ended prematurely", 
                    "connection", 
                    "timeout", 
                    "eventloopexception",
                    "protocolerror"
                ]):
                    if attempt < max_retries:
                        print(f"🔄 {prefix} agent failed (attempt {attempt + 1}), retrying: {str(e)}")
                        # Wait a bit before retrying
                        await asyncio.sleep(1 + attempt)  # Exponential backoff
                        continue
                    else:
                        # Max retries reached
                        print(f"❌ {prefix} agent failed after {max_retries + 1} attempts: {str(e)}")
                        await self._send_json_event("agent_chunk", prefix, f"\n[{prefix} agent failed after multiple attempts: {str(e)}]\n")
                        await self._send_json_event("agent_end", prefix)
                        return f"Error: {prefix} agent failed after {max_retries + 1} attempts"
                else:
                    # Non-retryable error, fail immediately
                    print(f"❌ {prefix} agent failed with non-retryable error: {str(e)}")
                    await self._send_json_event("agent_chunk", prefix, f"\n[{prefix} agent error: {str(e)}]\n")
                    await self._send_json_event("agent_end", prefix)
                    return f"Error: {str(e)}"
        
        # This should never be reached, but just in case
        return "Error: Unexpected failure in retry logic"


# Global queue for sub-agent streaming (imported from coordinator)
def get_streaming_queue():
    """Get the global streaming queue from coordinator module"""
    try:
        from .coordinator import sub_agent_queue
        return sub_agent_queue
    except ImportError:
        # Fallback queue if coordinator not available
        return asyncio.Queue()


def create_agent_streamer():
    """Create an AgentStreamer instance with the global queue"""
    queue = get_streaming_queue()
    return AgentStreamer(queue)