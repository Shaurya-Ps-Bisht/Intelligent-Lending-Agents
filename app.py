#!/usr/bin/env python3
"""
FastAPI application for Agentic Mortgage Assessment Workflow.
This will serve as the entrypoint for the AWS AgentCore service.
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any
from datetime import datetime, timezone
from dotenv import load_dotenv
import os
import uuid

from main import MortgageAssessmentSystem
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from bedrock_agentcore.memory import MemoryClient

# Load environment variables from .env file only for local development
# In AgentCore runtime, AWS credentials come from IAM role
is_agentcore_runtime = os.getenv('AWS_EXECUTION_ENV') or os.getenv('AWS_LAMBDA_FUNCTION_NAME')

if not is_agentcore_runtime:
    load_dotenv()
    print("🔧 Local development mode - loading .env file")
else:
    print("☁️ AgentCore runtime mode - using IAM role for AWS auth")
    # Set default values for AgentCore runtime if not already set
    if not os.getenv('AWS_REGION'):
        os.environ['AWS_REGION'] = 'ap-south-1'
    if not os.getenv('BEDROCK_MODEL_ID'):
        os.environ['BEDROCK_MODEL_ID'] = 'apac.amazon.nova-pro-v1:0'
    if not os.getenv('ENVIRONMENT'):
        os.environ['ENVIRONMENT'] = 'production'
    if not os.getenv('LOG_LEVEL'):
        os.environ['LOG_LEVEL'] = 'INFO'
    
    # Log the model configuration for debugging
    model_id = os.getenv('BEDROCK_MODEL_ID')
    print(f"🤖 BEDROCK MODEL CONFIGURED: {model_id}")
    print(f"🔍 Model Type: {'Amazon' if 'amazon' in model_id.lower() else 'Third-party'}")
    print(f"📍 AWS Region: {os.getenv('AWS_REGION')}")

app = BedrockAgentCoreApp()

# Global agent variable
agent = None

def create_agent():
    """Create the coordinator agent with streaming enabled"""
    from agents.coordinator import coordinator
    return coordinator

@app.entrypoint
async def invoke(payload, context):
    """Invoke the mortgage assessment workflow with streaming support."""
    global agent
    
    # Set CORS headers for the response
    cors_origin = os.getenv('CORS_ORIGIN', 'https://main.d19lpzp3c8q1uj.amplifyapp.com')
    cors_headers = {
        'Access-Control-Allow-Origin': cors_origin,
        'Access-Control-Allow-Methods': 'POST, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, Authorization, X-Amzn-Bedrock-AgentCore-Runtime-Session-Id',
        'Access-Control-Allow-Credentials': 'true'
    }
    
    # Try to set response headers if context supports it
    if hasattr(context, 'response_headers'):
        context.response_headers = cors_headers
    
    # Handle OPTIONS request for CORS preflight
    if payload.get("httpMethod") == "OPTIONS":
        return {
            "statusCode": 200,
            "headers": cors_headers,
            "body": ""
        }
    
    user_message = payload["prompt"]
    # actor_id is optional - use default if not provided
    actor_id = payload.get("actor_id", "system-user")
    
    session_id = context.session_id
    
    if not agent:
        agent = create_agent()
    
    if not session_id:
        raise Exception("Context session_id is not set")
    
    # Log the request for debugging (actor_id can be used for audit trails)
    print(f"🎭 Request from actor: {actor_id}")
    print(f"📝 Message: {user_message[:100]}...")
    
    # Import the sub-agent queue
    from agents.coordinator import sub_agent_queue
    
    # Clear any existing items in the queue
    while not sub_agent_queue.empty():
        try:
            sub_agent_queue.get_nowait()
        except:
            break
    
    # Create tasks for both coordinator streaming and sub-agent queue consumption
    import asyncio
    
    async def coordinator_stream():
        """Stream coordinator output with structured JSON format"""
        import json
        from datetime import datetime, timezone
        
        def get_timestamp():
            return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        
        def send_json_event(event_type: str, agent: str, data: str = None):
            event = {
                "type": event_type,
                "agent": agent,
                "timestamp": get_timestamp()
            }
            if data is not None:
                event["data"] = data
            return json.dumps(event, separators=(',', ':'))
        
        # Send coordinator start event
        start_event = send_json_event("agent_start", "COORDINATOR")
        await sub_agent_queue.put(("coordinator", start_event))
        
        buffer = ""
        chunk_count = 0
        
        async for event in agent.stream_async(user_message):
            if "data" in event:
                chunk = event["data"]
                buffer += chunk
                chunk_count += 1
                
                # Send chunks more frequently - either on word boundaries or every few chunks
                should_send = False
                
                # Send on natural boundaries (spaces, punctuation, newlines)
                if any(char in chunk for char in [" ", ".", "!", "?", "\n", ",", ";", ":", ")", "}", "]"]):
                    should_send = True
                
                # Also send every 10 chunks to avoid losing content
                elif chunk_count >= 10:
                    should_send = True
                    chunk_count = 0
                
                # Send if buffer gets too long (safety net)
                elif len(buffer) >= 50:
                    should_send = True
                
                if should_send and buffer:  # Changed from buffer.strip() to buffer to preserve whitespace
                    chunk_event = send_json_event("agent_chunk", "COORDINATOR", buffer)
                    await sub_agent_queue.put(("coordinator", chunk_event))
                    buffer = ""
                    chunk_count = 0
        
        # Send any remaining buffer
        if buffer:  # Changed from buffer.strip() to buffer to preserve whitespace
            chunk_event = send_json_event("agent_chunk", "COORDINATOR", buffer)
            await sub_agent_queue.put(("coordinator", chunk_event))
        
        # Send coordinator end event
        end_event = send_json_event("agent_end", "COORDINATOR")
        await sub_agent_queue.put(("coordinator", end_event))
        
        await sub_agent_queue.put(("done", None))
    
    async def queue_consumer():
        """Consume from the merged queue and yield JSON lines"""
        coordinator_task = asyncio.create_task(coordinator_stream())
        
        while True:
            try:
                source, json_line = await asyncio.wait_for(sub_agent_queue.get(), timeout=0.1)
                if source == "done":
                    break
                elif source in ["coordinator", "sub-agent"]:
                    # Yield the JSON line followed by newline for proper parsing
                    yield json_line + "\n"
            except asyncio.TimeoutError:
                if coordinator_task.done():
                    break
                continue
        
        await coordinator_task
    
    # Stream the merged output
    async for chunk in queue_consumer():
        yield chunk

if __name__ == "__main__":
    app.run()