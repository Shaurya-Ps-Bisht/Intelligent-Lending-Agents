"""
Master Orchestrator Agent for Mortgage Assessment Workflow
Role: Central coordinator managing the entire workflow using Agents as Tools pattern
"""

from strands import Agent, tool
from strands.models import BedrockModel
from typing import Dict, Any, AsyncGenerator
import json
import os
import asyncio
from datetime import datetime, timezone
from .tools.file_tools import write_json_file
from .logging_handlers import create_agent_handler

# Import the specialized agents
from .validation_agent import validation_agent
from .credit_risk_agent import credit_risk_agent
from .external_services_agent import external_services_agent
from .decisioning_agent import decisioning_agent

# Global queue for sub-agent streaming
import asyncio
sub_agent_queue = asyncio.Queue()

# Import streaming utility
from .streaming_utils import create_agent_streamer

# Wrap agents as tools following Strands pattern

@tool
async def validation_agent_tool(file_path: str) -> str:
    """
    Validate mortgage application against CAL schema and business rules.
    
    Args:
        file_path: Path to CAL application JSON file
        
    Returns:
        Validation results with status and any errors found
    """
    print("VALIDATION AGENT RUNNING")
    
    try:
        # Use the validation agent
        prompt = f"""
        Please validate the mortgage application at file path: {file_path}
        
        Follow these steps:
        1. Use gateway_read_s3_file to load the JSON data from S3 via AgentCore Gateway
        2. Use json_schema_validator to validate application against CAL schema
        3. Use business_rules_checker to verify business rules compliance
        4. Provide a comprehensive validation report
        
        Return your findings in JSON format with:
        - status: "VALID" or "INVALID"
        - errors: list of any errors found
        - warnings: list of any warnings
        - application_data: the loaded data if valid, null if invalid
        - s3_info: source file information
        """
        
        # Stream validation agent reasoning using utility
        streamer = create_agent_streamer()
        return await streamer.stream_agent_with_prefix(validation_agent, prompt, "VALIDATION")
        
    except Exception as e:
        error_result = {
            "status": "INVALID",
            "errors": [f"Validation error: {str(e)}"],
            "warnings": [],
            "application_data": None
        }
        return json.dumps(error_result)


@tool
async def credit_risk_agent_tool(application_data_json: str) -> str:
    """
    Assess credit risk and calculate financial metrics.
    
    Args:
        application_data_json: JSON string of CAL application data
        
    Returns:
        Risk assessment with LVR, DTI, serviceability metrics
    """
    try:
        # Use the credit risk agent
        prompt = f"""
        Please perform a comprehensive credit risk assessment on this mortgage application:
        
        {application_data_json}...
        
        Follow these steps:
        1. Use extract_financial_data to get all financial metrics from the CAL application
        2. Use risk_profiler to assess qualitative risk factors
        3. Evaluate each metric against standard lending criteria
        4. Provide overall risk assessment and recommendation
        
        Return your analysis in JSON format with:
        - financial_metrics: calculated values
        - risk_profile: risk assessment
        - metric_assessments: pass/fail status for each metric
        - overall_assessment: final recommendation
        """
        
        # Stream credit risk agent reasoning using utility
        streamer = create_agent_streamer()
        return await streamer.stream_agent_with_prefix(credit_risk_agent, prompt, "CREDIT_RISK")
        
    except Exception as e:
        error_result = {"error": f"Credit assessment failed: {str(e)}"}
        return json.dumps(error_result)





@tool
async def external_services_agent_tool(application_data_json: str, risk_data_json: str) -> str:
    """
    Coordinate external services (valuation and LMI assessment) in parallel.
    
    Args:
        application_data_json: JSON string of CAL application data
        risk_data_json: JSON string of risk assessment results
        
    Returns:
        Combined external services report
    """
    try:
        # Use the external services agent with intelligent tool selection
        prompt = f"""
        Please coordinate external services for this mortgage application:
        
        Application Data: {application_data_json}...
        Risk Assessment Data: {risk_data_json}...
        
        Intelligently coordinate the external services:
        1. Extract property data and LVR from the provided inputs
        2. ALWAYS use valuer_agent_tool for property valuation
        3. Check LVR value and conditionally use lmi_agent_tool:
           - If LVR > 80%: Use lmi_agent_tool for LMI assessment
           - If LVR ≤ 80%: Skip LMI (not required)
        4. If both services are needed, you can call them in parallel
        5. Return comprehensive combined results
        
        Make intelligent decisions based on the LVR to optimize processing time.
        """
        
        # Stream external services agent reasoning using utility
        streamer = create_agent_streamer()
        return await streamer.stream_agent_with_prefix(external_services_agent, prompt, "EXTERNAL_SERVICES")
        
    except Exception as e:
        error_result = {"error": f"External services failed: {str(e)}"}
        return json.dumps(error_result)


@tool
async def decisioning_agent_tool(validation_json: str, risk_json: str, external_json: str) -> str:
    """
    Make final credit decision based on all assessment results.
    
    Args:
        validation_json: Validation results
        risk_json: Risk assessment results  
        external_json: External services results
        
    Returns:
        Final CDA-compliant credit decision
    """
    try:
        # Parse the JSON inputs to extract key information for the prompt
        try:
            validation_data = json.loads(validation_json)
            risk_data = json.loads(risk_json)
            external_data = json.loads(external_json)
            
            validation_status = validation_data.get('status', 'UNKNOWN')
            overall_assessment = risk_data.get('overall_assessment', 'UNKNOWN')
            
        except json.JSONDecodeError:
            validation_status = 'PARSE_ERROR'
            overall_assessment = 'PARSE_ERROR'
        
        # Use the decisioning agent with complete data
        prompt = f"""
        Please make a final credit decision based on these comprehensive assessment reports:
        
        VALIDATION RESULTS:
        {validation_json}
        
        RISK ASSESSMENT:
        {risk_json}
        
        EXTERNAL SERVICES:
        {external_json}
        
        KEY STATUS INDICATORS:
        - Validation Status: {validation_status}
        - Overall Risk Assessment: {overall_assessment}
        
        Follow these steps:
        1. Synthesize a decision referring to the three JSON inputs (validation_json, risk_json, external_json) to combine all findings and determine the final decision
        2. If conditional approval, use condition_generator to create actionable conditions
        3. Generate a schema in accordance to the reference CDA schema using the load_schema
        4. Use gateway_write_s3_file to save the final CDA decision to S3 via Gateway with the their submissionid as name
        
        Decision Guidelines:
        - APPROVED: All metrics pass, low-medium risk
        - CONDITIONAL: Some metrics marginal but manageable
        - DECLINED: Critical failures or high risk
        
        IMPORTANT: Pay careful attention to the validation status. If status is "VALID", do not decline for validation reasons.
        
        Return a comprehensive CDA document with clear rationale and next steps, and confirm Gateway S3 upload.
        """
        
        # Stream decisioning agent reasoning using utility
        streamer = create_agent_streamer()
        return await streamer.stream_agent_with_prefix(decisioning_agent, prompt, "DECISIONING")
        
    except Exception as e:
        error_result = {"error": f"Decision generation failed: {str(e)}"}
        return json.dumps(error_result)


# Create the master orchestrator agent with intelligent workflow and tracing
coordinator = Agent(
    model=BedrockModel(
        model_id="apac.amazon.nova-pro-v1:0",
        streaming=True  # Enable streaming for coordinator
    ),
    system_prompt="""You are the Mortgage Application Coordinator. You manage a team of specialized async agents to process mortgage applications efficiently.

Your team consists of:
- validation_agent_tool: Validates applications against CAL schema and business rules
- credit_risk_agent_tool: Calculates LVR, DTI, serviceability and assesses risk
- external_services_agent_tool: Intelligently coordinates valuation and conditional LMI assessment
- decisioning_agent_tool: Makes final credit decisions and generates CDA documents

WORKFLOW PROCESS:
1. Use validation_agent_tool first - if validation fails, stop and decline
2. Use credit_risk_agent_tool with the validated application data
3. Use external_services_agent_tool with application and risk data
   - External services agent will intelligently decide:
     * ALWAYS call valuer_agent_tool for property valuation
     * CONDITIONALLY call lmi_agent_tool only if LVR > 80%
     * Can run both in parallel when both are needed
4. Use decisioning_agent_tool with all results to make final decision
5. Write the CDA document to output file

NOTE: Always pass the complete validate application to all tools

INTELLIGENT PROCESSING:
- External services agent makes smart decisions about which tools to use
- LMI assessment only runs when required (LVR > 80%)
- Sequential execution when only valuation is needed

IMPORTANT:
- Always pass data between agents as JSON strings
- Check each step for errors before proceeding
- Provide clear status updates throughout the process
- Generate comprehensive final reports

You are the orchestrator - delegate to your specialist agents and let them make intelligent decisions about tool usage.""",
    tools=[validation_agent_tool, credit_risk_agent_tool, external_services_agent_tool, decisioning_agent_tool],
    callback_handler=create_agent_handler("COORDINATOR", "coordinator"),
    trace_attributes={
        "agent.type": "mortgage_coordinator",
        "agent.specialization": "multi_agent_orchestrator",
        "agent.role": "workflow_coordinator",
        "system.version": "v1.0"
    }
)