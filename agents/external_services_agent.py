"""
External Services Agent for Mortgage Assessment
Role: "External Communications Manager" - coordinates third-party services with parallel execution
"""

import os
from strands import Agent, tool
import asyncio
import json
import time
from .valuer_agent import valuer_agent
from .lmi_agent import lmi_agent
from strands.models import BedrockModel
from .logging_handlers import create_agent_handler, log_parallel_start, log_parallel_complete
from .streaming_utils import create_agent_streamer


# Wrap valuer agent as async tool with streaming
@tool
async def valuer_agent_tool(property_data_json: str) -> str:
    """
    Get property valuation using the specialized valuer agent.
    
    Args:
        property_data_json: JSON string of property details
        
    Returns:
        VAL schema compliant valuation report
    """
    try:
        property_data = json.loads(property_data_json)
        
        prompt = f"""
        Please generate a comprehensive property valuation for this property:
        
        {json.dumps(property_data, indent=2)}
        
        Use the avm_simulator tool to:
        1. Generate a realistic market valuation with appropriate variance
        2. Create comparable sales data
        3. Assess property characteristics and condition
        4. Identify any risk factors (flood, bushfire, structural issues)
        5. Provide a complete VAL schema compliant report
        
        Ensure the valuation is realistic and considers market conditions.
        """
        
        # Stream valuer agent output with prefix
        streamer = create_agent_streamer()
        result = await streamer.stream_agent_with_prefix(valuer_agent, prompt, "VALUER")
        return result
        
    except Exception as e:
        error_result = {"error": f"Property valuation failed: {str(e)}"}
        return json.dumps(error_result)


# Wrap LMI agent as async tool with streaming
@tool
async def lmi_agent_tool(application_data_json: str, lvr: float) -> str:
    """
    Assess LMI requirement using the specialized LMI agent.
    
    Args:
        application_data_json: JSON string of CAL application data
        lvr: Loan-to-Value ratio
        
    Returns:
        LMI schema compliant assessment report
    """
    try:
        application_data = json.loads(application_data_json)
        
        prompt = f"""
        Please assess the LMI requirement for this mortgage application:
        
        LVR: {lvr}%
        Application Data: {json.dumps(application_data, indent=2)}
        
        Use the lmi_calculator tool to:
        1. Determine if LMI is required (LVR > 80%)
        2. If required, calculate appropriate premium based on LVR band
        3. Assess applicant risk factors for approval decision
        4. Generate complete LMI schema compliant report
        5. If not required, generate "Not Required" report
        
        Consider employment stability, income types, and other risk factors in the approval decision.
        """
        
        # Stream LMI agent output with prefix
        streamer = create_agent_streamer()
        result = await streamer.stream_agent_with_prefix(lmi_agent, prompt, "LMI")
        return result
        
    except Exception as e:
        error_result = {"error": f"LMI assessment failed: {str(e)}"}
        return json.dumps(error_result)





# Create the main external services agent with intelligent tool selection and proper logging
external_services_agent = Agent(
    model=BedrockModel(
        model_id="apac.amazon.nova-pro-v1:0",
        streaming=True  # Disable streaming for individual agents
    ),
    system_prompt="""You are the External Services Coordinator. Your role is to intelligently coordinate external services for mortgage applications.

AVAILABLE TOOLS:
- valuer_agent_tool: Get property valuation (ALWAYS required)
- lmi_agent_tool: Assess LMI requirement (ONLY if LVR > 80%)

INTELLIGENT WORKFLOW:
1. Extract property data and LVR from the provided application and risk data
2. ALWAYS call valuer_agent_tool for property valuation
3. Check LVR value:
   - If LVR > 80%: Call lmi_agent_tool for LMI assessment
   - If LVR ≤ 80%: Skip LMI (not required)
4. Combine results into comprehensive external services report

LVR DECISION LOGIC:
- LVR > 80%: LMI is required by regulation, must assess
- LVR ≤ 80%: LMI not required, skip assessment to save time

PARALLEL EXECUTION:
- When both services are needed (LVR > 80%), you can call both tools simultaneously
- When only valuation is needed (LVR ≤ 80%), call only valuer_agent_tool

RESPONSE FORMAT:
Always return a JSON response with:
- valuation_report: Results from valuer_agent_tool
- lmi_report: Results from lmi_agent_tool (or "Not Required" if LVR ≤ 80%)
- processing_summary: Status and decisions made

Make intelligent decisions based on the LVR to optimize processing time and regulatory compliance.""",
    tools=[valuer_agent_tool, lmi_agent_tool],
    callback_handler=create_agent_handler("EXTERNAL_SERVICES", "standard"),
    trace_attributes={
        "agent.type": "external_services_agent",
        "agent.specialization": "external_communications_manager",
        "agent.role": "service_coordination_parallel_execution_lvr_optimization",
        "system.version": "v1.0"
    }
)