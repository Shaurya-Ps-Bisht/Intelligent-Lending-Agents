import json
import boto3
import os
from datetime import datetime
from botocore.exceptions import ClientError

# Initialize S3 client
s3_client = boto3.client('s3')

def lambda_handler(event, context):
    """
    Unified Lambda handler for AgentCore Gateway:
    - Reads tool name from context.client_context.custom['bedrockAgentCoreToolName']
    - Reads arguments directly from event object
    """
    
    try:
        # Get tool name from context (AgentCore Gateway format)
        if hasattr(context, 'client_context') and context.client_context and hasattr(context.client_context, 'custom'):
            original_tool_name = context.client_context.custom.get('bedrockAgentCoreToolName', '')
            
            # Strip the target prefix (e.g., "UnifiedS3Handler___read_s3_file" -> "read_s3_file")
            delimiter = "___"
            if delimiter in original_tool_name:
                tool_name = original_tool_name[original_tool_name.index(delimiter) + len(delimiter):]
            else:
                tool_name = original_tool_name
        else:
            # Fallback for direct invocation (non-Gateway)
            tool_name = event.get('tool_name', '')
        
        # Arguments come directly from event object (Gateway format)
        arguments = event if not event.get('tool_name') else event.get('arguments', {})
        
        # Get bucket name from environment or arguments
        bucket_name = os.environ.get('S3_BUCKET_NAME')
        if not bucket_name:
            # Auto-detect bucket name
            sts_client = boto3.client('sts')
            account_id = sts_client.get_caller_identity()['Account']
            region = os.environ.get('AWS_REGION', 'ap-south-1')
            bucket_name = f"homebuying-agents-{account_id}-{region}"
        
        print(f"Tool: {tool_name}, Arguments: {arguments}, Bucket: {bucket_name}")
        
        # Route to appropriate handler based on tool name
        if 'read_s3_file' in tool_name:
            return handle_read_s3_file(bucket_name, arguments)
        elif 'write_s3_file' in tool_name:
            return handle_write_s3_file(bucket_name, arguments)
        elif 'list_s3_files' in tool_name:
            return handle_list_s3_files(bucket_name, arguments)
        else:
            return create_error_response(f"Unknown tool: {tool_name}")
            
    except Exception as e:
        return create_error_response(f"Lambda handler error: {str(e)}")

def handle_read_s3_file(bucket_name, arguments):
    """Handle read_s3_file tool"""
    try:
        file_path = arguments.get('file_path', '')
        
        if not file_path:
            return create_error_response("file_path parameter is required")
        
        # Ensure proper path format
        if file_path.startswith('input/') or file_path.startswith('output/') or file_path.startswith('temp/'):
            # Full path provided, use as-is
            s3_key = file_path
        elif file_path.startswith('input'):
            # Partial path starting with 'input'
            s3_key = f"input/mortgage-applications/{file_path.replace('input/', '')}"
        else:
            # Just filename, assume input folder
            s3_key = f"input/mortgage-applications/{file_path}"

        
        # Read file from S3
        response = s3_client.get_object(Bucket=bucket_name, Key=file_path)
        content = response['Body'].read().decode('utf-8')
        
        # Validate JSON
        try:
            json.loads(content)
        except json.JSONDecodeError:
            return create_error_response(f"File {file_path} is not valid JSON")
        
        return create_success_response({
            "content": content,
            "file_path": file_path,
            "size_bytes": len(content.encode('utf-8')),
            "last_modified": response.get('LastModified', '').isoformat() if response.get('LastModified') else None
        })
        
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'NoSuchKey':
            return create_error_response(f"File not found: {file_path}")
        elif error_code == 'NoSuchBucket':
            return create_error_response(f"Bucket not found: {bucket_name}")
        else:
            return create_error_response(f"S3 error: {str(e)}")
    except Exception as e:
        return create_error_response(f"Read error: {str(e)}")

def handle_write_s3_file(bucket_name, arguments):
    """Handle write_s3_file tool"""
    try:
        content = arguments.get('content', '')
        filename = arguments.get('filename', '')
        folder = arguments.get('folder', 'output')
        
        if not content:
            return create_error_response("content parameter is required")
        if not filename:
            return create_error_response("filename parameter is required")
        
        # Construct S3 key
        if folder == 'output':
            s3_key = f"output/decisions/{filename}"
        elif folder == 'temp':
            s3_key = f"temp/processing/{filename}"
        else:
            s3_key = f"{folder}/{filename}"
        
        # Write to S3
        s3_client.put_object(
            Bucket=bucket_name,
            Key=s3_key,
            Body=content.encode('utf-8'),
            ContentType='application/json'
        )
        
        return create_success_response({
            "s3_url": f"s3://{bucket_name}/{s3_key}",
            "file_path": s3_key,
            "size_bytes": len(content.encode('utf-8')),
            "timestamp": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return create_error_response(f"Write error: {str(e)}")

def handle_list_s3_files(bucket_name, arguments):
    """Handle list_s3_files tool"""
    try:
        prefix = arguments.get('prefix', 'input')
        max_keys = arguments.get('max_keys', 100)
        
        # Ensure proper prefix format
        if prefix == 'input':
            prefix = 'input/mortgage-applications/'
        elif prefix == 'output':
            prefix = 'output/decisions/'
        elif prefix == 'temp':
            prefix = 'temp/processing/'
        elif not prefix.endswith('/'):
            prefix += '/'
        
        # List objects
        response = s3_client.list_objects_v2(
            Bucket=bucket_name,
            Prefix=prefix,
            MaxKeys=max_keys
        )
        
        files = []
        for obj in response.get('Contents', []):
            files.append({
                "filename": obj['Key'].split('/')[-1],
                "full_path": obj['Key'],
                "size": obj['Size'],
                "last_modified": obj['LastModified'].isoformat()
            })
        
        return create_success_response({
            "files": files,
            "total_count": len(files),
            "prefix": prefix,
            "bucket": bucket_name
        })
        
    except Exception as e:
        return create_error_response(f"List error: {str(e)}")

def create_success_response(data):
    """Create successful response"""
    return {
        "statusCode": 200,
        "body": json.dumps({
            "success": True,
            **data
        })
    }

def create_error_response(error_message):
    """Create error response"""
    return {
        "statusCode": 400,
        "body": json.dumps({
            "success": False,
            "error": error_message
        })
    }