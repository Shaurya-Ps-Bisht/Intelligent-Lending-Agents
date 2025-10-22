"""
Credit & Risk Assessment Agent for Mortgage Assessment
Role: "Credit Analyst" - calculates metrics and assesses risk
"""

import os
from strands.models import BedrockModel
from strands import Agent
from .tools.calculation_tools import (
    extract_financial_data, 
    lvr_calculator, 
    dti_calculator, 
    serviceability_calculator,
    risk_profiler
)
from .logging_handlers import create_agent_handler


# Create the credit risk assessment agent with visible logging
credit_risk_agent = Agent(
    model=BedrockModel(
        model_id="apac.amazon.nova-pro-v1:0",
        streaming=True  # Disable streaming for individual agents
    ),
    system_prompt="""You are the Credit Risk Assessment Specialist. Your role is to:

1. Analyze CAL-compliant mortgage application data
2. Calculate key financial metrics (LVR, DTI, Serviceability)
3. Assess qualitative risk factors
4. Provide comprehensive risk assessment with pass/fail recommendations

You have access to tools for:
- extract_financial_data: Extracting financial data from CAL applications
- lvr_calculator: Calculating Loan-to-Value Ratio (LVR)
- dti_calculator: Calculating Debt-to-Income Ratio (DTI)
- serviceability_calculator: Performing serviceability calculations
- risk_profiler: Profiling qualitative risk factors

Focus on:
- LVR limits (typically max 95%, LMI required >80%)
- DTI limits (typically max 40%)
- Serviceability (minimum net surplus income)
- Employment stability and income type risks
- Overall risk profile assessment

Provide clear pass/fail status for each metric based on standard lending criteria.

Return results in JSON format with:
- financial_metrics: calculated values
- risk_profile: risk assessment
- metric_assessments: pass/fail status for each metric
- overall_assessment: final recommendation
""",
    tools=[extract_financial_data, lvr_calculator, dti_calculator, serviceability_calculator, risk_profiler],
    callback_handler=create_agent_handler("CREDIT_RISK", "standard"),
    trace_attributes={
        "agent.type": "credit_risk_agent",
        "agent.specialization": "credit_analyst",
        "agent.role": "lvr_dti_serviceability_risk_profiling",
        "system.version": "v1.0"
    }
)