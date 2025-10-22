"""
AgentCore Gateway Tools for Homebuying Agents
Generated configuration for using Lambda functions via Gateway
"""

import os
import json
import httpx
import asyncio
from datetime import datetime, timedelta
from strands import tool
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode


class GatewayTokenManager:
    """Manages OAuth tokens with automatic refresh"""
    
    def __init__(self):
        # Priority order: Environment Variables > Config File > Error
        self.client_id = self._get_config_value('GATEWAY_CLIENT_ID', 'client_id')
        self.client_secret = self._get_config_value('GATEWAY_CLIENT_SECRET', 'client_secret')
        self.token_endpoint = self._get_config_value('GATEWAY_TOKEN_ENDPOINT', 'token_endpoint')
        self.scope = self._get_config_value('GATEWAY_SCOPE', 'scope')
        self.gateway_url = self._get_config_value('GATEWAY_MCP_URL', 'mcp_url')
        
        # Validate required configuration
        required_configs = {
            'client_id': self.client_id,
            'client_secret': self.client_secret,
            'token_endpoint': self.token_endpoint,
            'scope': self.scope,
            'gateway_url': self.gateway_url
        }
        
        missing_configs = [key for key, value in required_configs.items() if not value]
        if missing_configs:
            # In AgentCore Runtime, environment variables are injected at startup
            # If running locally, provide helpful error message
            is_agentcore_runtime = os.getenv('AWS_EXECUTION_ENV') or os.getenv('AWS_LAMBDA_FUNCTION_NAME')
            
            if is_agentcore_runtime:
                raise ValueError(
                    f"Missing Gateway configuration in AgentCore Runtime: {', '.join(missing_configs)}. "
                    f"Please ensure environment variables are set in AgentCore deployment."
                )
            else:
                raise ValueError(
                    f"Missing Gateway configuration: {', '.join(missing_configs)}. "
                    f"For local development: set environment variables or provide unified_gateway_config.json. "
                    f"For AgentCore Runtime: ensure environment variables are configured in deployment."
                )
        
        self._token = None
        self._expires_at = None
    
    def _get_config_value(self, env_var: str, config_key: str) -> str:
        """Get configuration value from environment variable or config file"""
        # 1. Try environment variable first
        env_value = os.getenv(env_var)
        if env_value:
            return env_value
        
        # 2. Try config file
        try:
            with open('unified_gateway_config.json', 'r') as f:
                config = json.load(f)
            
            oauth_config = config['gateway_info']['oauth_config']
            if config_key == 'mcp_url':
                return config['gateway_info']['mcp_url']
            else:
                return oauth_config[config_key]
                
        except Exception:
            # Config file not found or invalid
            return None
    
    async def get_token(self):
        """Get valid token, refreshing if needed"""
        if self._token and self._expires_at > datetime.now():
            return self._token
        
        # Fetch new token
        async with httpx.AsyncClient() as client:
            response = await client.post(
                self.token_endpoint,
                data={
                    'grant_type': 'client_credentials',
                    'client_id': self.client_id,
                    'client_secret': self.client_secret,
                    'scope': self.scope
                },
                headers={'Content-Type': 'application/x-www-form-urlencoded'}
            )
            data = response.json()
            self._token = data['access_token']
            # Buffer expiry by 5 minutes
            expires_in = data.get('expires_in', 3600) - 300
            self._expires_at = datetime.now() + timedelta(seconds=expires_in)
            return self._token


# Initialize token manager
token_manager = GatewayTokenManager()


async def call_gateway_tool(tool_name: str, arguments: dict):
    """Call Gateway tool with OAuth authentication"""
    tracer = trace.get_tracer(__name__)
    
    with tracer.start_as_current_span(
        f"gateway_tool.{tool_name}",
        attributes={
            "gen_ai.system": "homebuying-agents",
            "gen_ai.tool.name": tool_name,
            "gen_ai.operation.name": "gateway_tool_call",
            "gateway.mcp_url": token_manager.gateway_url,
            "gen_ai.event.start_time": datetime.now().isoformat(),
        }
    ) as span:
        try:
            token = await token_manager.get_token()
            
            span.set_attributes({
                "gateway.tool_arguments": json.dumps(arguments)[:500],
                "gateway.authentication": "oauth_bearer",
                "gateway.mcp_url": token_manager.gateway_url
            })
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    token_manager.gateway_url,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/call",
                        "params": {
                            "name": tool_name,
                            "arguments": arguments
                        }
                    }
                )
                
                result = response.json()
                
                if 'error' in result:
                    error_msg = f"Gateway tool error: {result['error']}"
                    span.set_status(Status(StatusCode.ERROR, error_msg))
                    span.set_attributes({
                        "gen_ai.event.end_time": datetime.now().isoformat(),
                        "error.message": error_msg,
                        "gateway.call_success": False
                    })
                    raise Exception(error_msg)
                
                span.set_status(Status(StatusCode.OK))
                span.set_attributes({
                    "gen_ai.event.end_time": datetime.now().isoformat(),
                    "gateway.call_success": True,
                    "gen_ai.choice": str(result.get('result', ''))[:500]
                })
                
                return result.get('result')
                
        except Exception as e:
            span.set_status(Status(StatusCode.ERROR, str(e)))
            span.set_attributes({
                "gen_ai.event.end_time": datetime.now().isoformat(),
                "error.type": type(e).__name__,
                "error.message": str(e),
                "gateway.call_success": False
            })
            raise


@tool
async def gateway_read_s3_file(file_path: str) -> str:
    """
    Read mortgage application files from S3 via Gateway Lambda.
    
    Args:
        file_path: Path to the mortgage application file (e.g., 'perf_candidate.json')
        
    Returns:
        JSON string content of the file
    """
    result = await call_gateway_tool("UnifiedS3Handler___read_s3_file", {"file_path": file_path})
    
    # Parse Gateway response format
    if isinstance(result, dict) and not result.get('isError', False):
        content = result.get('content', [])
        if isinstance(content, list) and len(content) > 0:
            lambda_response = json.loads(content[0]['text'])
            if lambda_response.get('statusCode') == 200:
                body = json.loads(lambda_response['body'])
                if body.get('success'):
                    return body['content']
                else:
                    return json.dumps({"error": body.get('error', 'Unknown error')})
            else:
                body = json.loads(lambda_response['body'])
                return json.dumps({"error": body.get('error', 'Lambda error')})
        else:
            return json.dumps({"error": "Invalid Gateway response format"})
    else:
        return json.dumps({"error": "Gateway tool execution failed", "result": result})


@tool
async def gateway_write_s3_file(content: str, filename: str, folder: str = "output") -> str:
    """
    Write CDA decisions to S3 via Gateway Lambda.
    
    Args:
        content: JSON string content to write
        filename: Name of the file (e.g., 'decision_APP-2024-001.json')
        folder: Folder type ('output', 'temp', or custom path)
        
    Returns:
        S3 URL and metadata of the written file
    """
    result = await call_gateway_tool("UnifiedS3Handler___write_s3_file", {
        "content": content,
        "filename": filename,
        "folder": folder
    })
    
    # Parse Gateway response format
    if isinstance(result, dict) and not result.get('isError', False):
        content_list = result.get('content', [])
        if isinstance(content_list, list) and len(content_list) > 0:
            lambda_response = json.loads(content_list[0]['text'])
            if lambda_response.get('statusCode') == 200:
                body = json.loads(lambda_response['body'])
                if body.get('success'):
                    return json.dumps({
                        "s3_url": body.get('s3_url'),
                        "file_path": body.get('file_path'),
                        "size_bytes": body.get('size_bytes'),
                        "timestamp": body.get('timestamp')
                    })
                else:
                    return json.dumps({"error": body.get('error', 'Unknown error')})
            else:
                body = json.loads(lambda_response['body'])
                return json.dumps({"error": body.get('error', 'Lambda error')})
        else:
            return json.dumps({"error": "Invalid Gateway response format"})
    else:
        return json.dumps({"error": "Gateway tool execution failed", "result": result})


@tool
async def gateway_list_s3_files(prefix: str = "input") -> str:
    """
    List available files in S3 via Gateway Lambda.
    
    Args:
        prefix: Folder to list ('input', 'output', 'temp', or custom path)
        
    Returns:
        JSON string with list of available files
    """
    result = await call_gateway_tool("UnifiedS3Handler___list_s3_files", {"prefix": prefix})
    
    # Parse Gateway response format
    if isinstance(result, dict) and not result.get('isError', False):
        content_list = result.get('content', [])
        if isinstance(content_list, list) and len(content_list) > 0:
            lambda_response = json.loads(content_list[0]['text'])
            if lambda_response.get('statusCode') == 200:
                body = json.loads(lambda_response['body'])
                if body.get('success'):
                    return json.dumps({
                        "files": body.get('files', []),
                        "total_count": body.get('total_count', 0),
                        "prefix": body.get('prefix'),
                        "bucket": body.get('bucket')
                    })
                else:
                    return json.dumps({"error": body.get('error', 'Unknown error')})
            else:
                body = json.loads(lambda_response['body'])
                return json.dumps({"error": body.get('error', 'Lambda error')})
        else:
            return json.dumps({"error": "Invalid Gateway response format"})
    else:
        return json.dumps({"error": "Gateway tool execution failed", "result": result})
