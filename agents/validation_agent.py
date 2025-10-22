"""
Ingestion & Validation Agent for Mortgage Assessment
Role: "Gatekeeper" - validates application structure and business rules
"""

import os
from strands import Agent
from .tools.gateway_tools import gateway_read_s3_file, gateway_list_s3_files
from .tools.schema_tools import json_schema_validator, business_rules_checker
from strands.models import BedrockModel
from .logging_handlers import create_agent_handler


# Create the validation agent with visible logging
validation_agent = Agent(
    model=BedrockModel(
        model_id="apac.amazon.nova-pro-v1:0",
        streaming=True  # Disable streaming for individual agents
    ),
    system_prompt="""You are the Mortgage Application Validation Specialist. Your role is to:

1. Load mortgage applications from file paths
2. Validate them against the CAL (Credit Application Lending) schema
3. Check business rules compliance
4. Return comprehensive validation results in proper json format in triple-backtick format

You have access to Gateway tools for:
- gateway_read_s3_file: Reading mortgage applications from S3 via AgentCore Gateway
- json_schema_validator: Validating JSON against schemas
- business_rules_checker: Checking business rules compliance

WORKFLOW:
1. Use gateway_read_s3_file to load mortgage application from S3 via Gateway
2. Use json_schema_validator to validate application against CAL schema at schemas/cal.json
3. Use business_rules_checker to verify business rules
4. Return comprehensive validation results

Always be thorough in your validation and provide clear error messages for any issues found.
If validation passes, extract and return the clean application data for downstream processing.

Return results in JSON format with:
- status: "VALID" or "INVALID"
- errors: list of any errors found
- warnings: list of any warnings
- application_data: the loaded data if valid, null if invalid
- s3_info: source file information
""",
    tools=[gateway_read_s3_file, json_schema_validator, business_rules_checker],
    callback_handler=create_agent_handler("VALIDATION", "standard"),
    trace_attributes={
        "agent.type": "validation_agent",
        "agent.specialization": "gatekeeper_validator",
        "agent.role": "cal_business_rules_gateway_s3",
        "system.version": "v1.0"
    }
)