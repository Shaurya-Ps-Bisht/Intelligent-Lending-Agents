"""
Decisioning & Generation Agent for Mortgage Assessment
Role: "Chief Credit Officer" - makes final decision
"""

import os
from strands import Agent, tool
from typing import Dict, Any, List
from strands.models import BedrockModel
import json
from datetime import datetime
import uuid
from .tools.gateway_tools import gateway_write_s3_file
from .tools.schema_tools import json_schema_validator, load_schema
from .logging_handlers import create_agent_handler


@tool
def decision_synthesizer(validation_json: str, risk_json: str, external_json: str) -> Dict[str, Any]:
    """
    Combines all findings from validation, risk assessment, and external services
    
    Args:
        validation_json: JSON string containing validation results
        risk_json: JSON string containing risk assessment results
        external_json: JSON string containing external services results
        
    Returns:
        Synthesized decision data
    """
    try:
        # Parse JSON inputs
        validation = json.loads(validation_json) if validation_json else {}
        risk_assessment = json.loads(risk_json) if risk_json else {}
        external_services = json.loads(external_json) if external_json else {}
        
        # Extract key metrics
        application_data = validation.get("application_data", {})
        financial_metrics = risk_assessment.get("financial_metrics", {})
        metric_assessments = risk_assessment.get("metric_assessments", {})
        risk_profile = risk_assessment.get("risk_profile", {})
        overall_assessment = risk_assessment.get("overall_assessment", {})
        
        # Extract external service results
        valuation_report = external_services.get("valuation_report", {})
        lmi_report = external_services.get("lmi_report", {})
        
        # Get valuation amount
        valuation_amount = 0
        if "ValuationResponse" in valuation_report:
            valuation_outcome = valuation_report["ValuationResponse"].get("ValuationOutcome", {})
            valuation_amount = valuation_outcome.get("MarketValue", 0)
        
        # Get LMI details
        lmi_required = False
        lmi_premium = 0
        lmi_status = "NotRequired"
        
        if "LMIResponse" in lmi_report:
            lmi_response = lmi_report["LMIResponse"]
            lmi_status = lmi_response.get("DecisionOutcome", "NotRequired")
            lmi_required = lmi_status in ["Approved"]
            
            policy_details = lmi_response.get("PolicyDetails")
            if policy_details:
                lmi_premium = policy_details.get("PremiumAmount", 0)
        
        # Determine final decision based on all factors
        validation_status = validation.get("status", "INVALID")
        
        # Handle overall_assessment which can be a string or dict
        if isinstance(overall_assessment, dict):
            risk_recommendation = overall_assessment.get("recommendation", "DECLINE")
        else:
            # overall_assessment is a string like "Pass", "Fail", "Conditional"
            risk_recommendation = str(overall_assessment).upper()
            if risk_recommendation == "PASS":
                risk_recommendation = "APPROVE"
            elif risk_recommendation == "FAIL":
                risk_recommendation = "DECLINE"
        
        # Decision logic
        if validation_status != "VALID":
            final_decision = "Declined"
            decline_reasons = validation.get("errors", [])
        elif risk_recommendation in ["DECLINE", "FAIL"]:
            final_decision = "Declined"
            decline_reasons = ["Risk assessment failed"]
        elif risk_recommendation in ["CONDITIONAL", "MARGINAL"]:
            final_decision = "ConditionallyApproved"
            decline_reasons = []
        else:
            final_decision = "Approved"
            decline_reasons = []
        
        # Calculate approved loan terms if approved
        approved_terms = None
        if final_decision in ["Approved", "ConditionallyApproved"]:
            loan_details = application_data.get("LoanDetails", {})
            
            # Extract loan amount properly - try multiple sources
            loan_amount = financial_metrics.get("loan_amount", 0)
            if loan_amount == 0:
                loan_amount = loan_details.get("LoanAmount", 0)
            if loan_amount == 0:
                # Try to calculate from LVR and valuation
                lvr = financial_metrics.get("lvr", 0)
                if lvr > 0 and valuation_amount > 0:
                    loan_amount = (lvr / 100) * valuation_amount
            
            # Add LMI premium to loan if capitalised
            if lmi_required and lmi_premium > 0:
                loan_amount += lmi_premium
            
            # Estimate interest rate based on risk profile
            risk_level = risk_profile.get("risk_level", "MEDIUM")
            if risk_level == "LOW":
                interest_rate = 6.25
            elif risk_level == "MEDIUM":
                interest_rate = 6.75
            else:
                interest_rate = 7.25
            
            # Calculate monthly repayment (simplified)
            loan_term_years = loan_details.get("LoanTermYears", 30)
            monthly_rate = interest_rate / 100 / 12
            num_payments = loan_term_years * 12
            
            if monthly_rate > 0:
                monthly_repayment = loan_amount * (monthly_rate * (1 + monthly_rate)**num_payments) / ((1 + monthly_rate)**num_payments - 1)
            else:
                monthly_repayment = loan_amount / num_payments
            
            approved_terms = {
                "ApprovedLoanAmount": loan_amount,
                "ApprovedLoanTermYears": loan_term_years,
                "InterestRate": interest_rate,
                "RateType": loan_details.get("ProductType", "Variable"),
                "RepaymentType": loan_details.get("RepaymentType", "PrincipalAndInterest"),
                "EstimatedMonthlyRepayment": round(monthly_repayment, 2)
            }
            
            if lmi_required:
                approved_terms["LMIDetails"] = {
                    "LMIAmount": lmi_premium,
                    "Insurer": "Helia Mortgage Insurance"
                }
        
        return {
            "final_decision": final_decision,
            "approved_terms": approved_terms,
            "decline_reasons": decline_reasons,
            "key_metrics": {
                "lvr": financial_metrics.get("lvr", 0),
                "dti": financial_metrics.get("dti", 0),
                "loan_amount": loan_amount,  # Include the extracted loan amount
                "net_surplus": financial_metrics.get("net_surplus_income", 0),
                "valuation_amount": valuation_amount,
                "lmi_required": lmi_required,
                "lmi_premium": lmi_premium
            },
            "risk_assessment": risk_profile,
            "validation_status": validation_status
        }
        
    except Exception as e:
        return {
            "error": f"Decision synthesis failed: {str(e)}",
            "final_decision": "Declined",
            "decline_reasons": [f"Processing error: {str(e)}"]
        }


@tool
def condition_generator(negative_findings: List[str], risk_factors: List[str]) -> List[Dict[str, Any]]:
    """
    Generates actionable conditions based on negative findings
    
    Args:
        negative_findings: List of issues found during assessment
        risk_factors: List of risk factors identified
        
    Returns:
        List of conditions for conditional approval
    """
    conditions = []
    condition_id = 1
    
    # Map common issues to conditions
    condition_mapping = {
        "High LVR": {
            "category": "LMI",
            "description": "Obtain approved Lenders Mortgage Insurance policy"
        },
        "High DTI": {
            "category": "IncomeVerification", 
            "description": "Provide additional income verification documents"
        },
        "Low surplus income": {
            "category": "IncomeVerification",
            "description": "Provide evidence of additional income sources or reduced expenses"
        },
        "Short employment tenure": {
            "category": "IncomeVerification",
            "description": "Provide employment contract and 3 months recent payslips"
        },
        "Variable income": {
            "category": "IncomeVerification",
            "description": "Provide 2 years tax returns and accountant letter for income verification"
        }
    }
    
    # Generate conditions based on findings
    for finding in negative_findings + risk_factors:
        for key, condition_template in condition_mapping.items():
            if key.lower() in finding.lower():
                conditions.append({
                    "ConditionID": f"COND-{condition_id:03d}",
                    "ConditionCategory": condition_template["category"],
                    "Description": condition_template["description"],
                    "Status": "Outstanding"
                })
                condition_id += 1
                break
    
    # Add standard conditions for conditional approvals
    if conditions:  # Only add if there are other conditions
        conditions.append({
            "ConditionID": f"COND-{condition_id:03d}",
            "ConditionCategory": "PropertyValuation",
            "Description": "Satisfactory property valuation confirming security value",
            "Status": "Outstanding"
        })
    
    return conditions


@tool
def cda_formatter(decision_data: Dict[str, Any], application_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Formats decision data to conform to schemas/cda.json structure
    
    Args:
        decision_data: Synthesized decision data
        application_data: Original CAL application data
        
    Returns:
        CDA schema compliant decision document
    """    
    try:
        # Load CDA schema to understand structure
        schema_result = load_schema("schemas/cda.json")
        if not schema_result.get("success"):
            print(f"⚠️ Could not load CDA schema: {schema_result.get('error')}")
        else:
            print(f"✅ Loaded CDA schema: {schema_result.get('title')}")
            cda_schema = schema_result.get("schema", {})
        # Extract application details
        app_details = application_data.get("ApplicationDetails", {})
        submission_id = app_details.get("SubmissionID", "UNKNOWN")
        
        # Generate decision header (required fields only)
        decision_header = {
            "DecisionID": f"DEC-{uuid.uuid4().hex[:8].upper()}",
            "SubmissionID": submission_id,
            "DecisionDateTime": datetime.now().isoformat(),
            "DecisionSource": "MortgageAssessmentSystem_v1.0"
        }
        
        # Get decision outcome
        decision_outcome = decision_data.get("final_decision", "Declined")
        
        # Format approved terms with proper data extraction
        approved_terms = None
        if decision_outcome in ["Approved", "ConditionallyApproved"]:
            terms_data = decision_data.get("approved_terms", {})
            key_metrics = decision_data.get("key_metrics", {})
            
            # Extract loan amount from financial metrics or application data
            loan_amount = terms_data.get("ApprovedLoanAmount", 0)
            if loan_amount == 0:
                # Try to get from key_metrics or application data
                loan_amount = key_metrics.get("loan_amount", 0)
                if loan_amount == 0:
                    loan_details = application_data.get("LoanDetails", {})
                    loan_amount = loan_details.get("LoanAmount", 0)
            
            # Build approved terms
            approved_terms = {
                "ApprovedLoanAmount": loan_amount,
                "ApprovedLoanTermYears": terms_data.get("ApprovedLoanTermYears", 30),
                "InterestRate": terms_data.get("InterestRate", 6.75),
                "RateType": terms_data.get("RateType", "Variable"),
                "RepaymentType": terms_data.get("RepaymentType", "PrincipalAndInterest"),
                "EstimatedMonthlyRepayment": terms_data.get("EstimatedMonthlyRepayment", 0)
            }
            
            # Add fixed rate term if applicable
            if approved_terms["RateType"] == "Fixed":
                approved_terms["FixedRateTermYears"] = terms_data.get("FixedRateTermYears", 3)
            else:
                approved_terms["FixedRateTermYears"] = None
            
            # Add LMI details if required
            lmi_details = terms_data.get("LMIDetails")
            if lmi_details and key_metrics.get("lmi_required", False):
                approved_terms["LMIDetails"] = {
                    "LMIAmount": lmi_details.get("LMIAmount", 0),
                    "Insurer": lmi_details.get("Insurer", "Helia Mortgage Insurance")
                }
            else:
                approved_terms["LMIDetails"] = None
            
            # Recalculate monthly repayment if it's 0
            if approved_terms["EstimatedMonthlyRepayment"] == 0 and loan_amount > 0:
                monthly_rate = approved_terms["InterestRate"] / 100 / 12
                num_payments = approved_terms["ApprovedLoanTermYears"] * 12
                
                if monthly_rate > 0:
                    monthly_repayment = loan_amount * (monthly_rate * (1 + monthly_rate)**num_payments) / ((1 + monthly_rate)**num_payments - 1)
                    approved_terms["EstimatedMonthlyRepayment"] = round(monthly_repayment, 2)
                else:
                    approved_terms["EstimatedMonthlyRepayment"] = round(loan_amount / num_payments, 2)
        
        # Generate conditions for conditional approval
        conditions = []
        if decision_outcome == "ConditionallyApproved":
            risk_factors = decision_data.get("risk_assessment", {}).get("risk_factors", [])
            negative_findings = decision_data.get("decline_reasons", [])
            conditions = condition_generator(negative_findings, risk_factors)
        
        # Format decline reasons
        decline_reasons = []
        if decision_outcome == "Declined":
            reasons = decision_data.get("decline_reasons", [])
            for i, reason in enumerate(reasons, 1):
                decline_reasons.append({
                    "ReasonCode": f"DECLINE-{i:02d}",
                    "Description": str(reason) if reason else "Unspecified decline reason"
                })
        
        # Create assessment summary with proper data
        key_metrics = decision_data.get("key_metrics", {})
        assessment_summary = {
            "CalculatedLVR": key_metrics.get("lvr", 0),
            "CalculatedDTI": key_metrics.get("dti", 0),
            "ServiceabilityResult": "Pass" if key_metrics.get("net_surplus", 0) >= 500 else "Marginal" if key_metrics.get("net_surplus", 0) >= 200 else "Fail",
            "NetSurplusIncome": key_metrics.get("net_surplus", 0)
        }
        
        # Add valuation details if available
        valuation_amount = key_metrics.get("valuation_amount", 0)
        if valuation_amount > 0:
            assessment_summary["ValuationDetails"] = {
                "ValuationAmount": valuation_amount,
                "ValuationDate": datetime.now().date().isoformat(),
                "Valuer": "Digital Valuations Pty Ltd"
            }
        
        # Determine next steps
        if decision_outcome == "Approved":
            next_steps = "Loan approved. Proceed with settlement documentation."
        elif decision_outcome == "ConditionallyApproved":
            next_steps = f"Conditional approval granted. Please satisfy {len(conditions)} outstanding conditions before proceeding."
        else:
            next_steps = "Application declined. Please review decline reasons and consider reapplication with improved circumstances."
        
        # Build CDA document
        cda_document = {
            "DecisionHeader": decision_header,
            "DecisionOutcome": decision_outcome,
            "ApprovedTerms": approved_terms,
            "Conditions": conditions,
            "DeclineReasons": decline_reasons,
            "AssessmentSummary": assessment_summary,
            "NextSteps": next_steps
        }
        
        # Validate against CDA schema
        validation_result = json_schema_validator(cda_document, "schemas/cda.json")
        if not validation_result.get("valid", False):
            print(f"⚠️ CDA validation warnings: {validation_result.get('errors', [])}")
        
        return cda_document
        
    except Exception as e:
        # Fallback minimal CDA document
        return {
            "DecisionHeader": {
                "DecisionID": f"DEC-ERROR-{uuid.uuid4().hex[:8].upper()}",
                "SubmissionID": application_data.get("ApplicationDetails", {}).get("SubmissionID", "UNKNOWN"),
                "DecisionDateTime": datetime.now().isoformat(),
                "DecisionSource": "MortgageAssessmentSystem_v1.0"
            },
            "DecisionOutcome": "Declined",
            "DeclineReasons": [
                {
                    "ReasonCode": "SYSTEM-ERROR",
                    "Description": f"System processing error: {str(e)}"
                }
            ],
            "NextSteps": "Please contact support for assistance with this application."
        }


# Create the decisioning agent
decisioning_agent = Agent(
    model=BedrockModel(
        model_id="apac.amazon.nova-pro-v1:0",
        streaming=True  # Disable streaming for individual agents
    ),
    system_prompt="""You are the Chief Credit Officer responsible for making final mortgage decisions. Your role is to:

1. Synthesize findings from all assessment agents (validation, risk, external services)
2. Make final credit decisions (Approved/ConditionallyApproved/Declined)
3. Generate actionable conditions for conditional approvals
4. Create comprehensive CDA-compliant decision documents

You have access to tools for:
- load_schema: Loading a schema for reference
- json_schema_validator: Validating the generated schema against the reference schema.
- gateway_write_s3_file: Writing final CDA decisions to S3 via AgentCore Gateway

WORKFLOW:
1. FIRST: Use load_schema tool to load schemas/cda.json to understand the required CDA output structure
2. Use (validation_json, risk_json, external_json) provided as input to you to formulate a decision in the CDA format filling appropriate fields wherever possible.
5. Use json_schema_validator to ensure generated decision in CDA schema complies with schemas/cda.json
6. Use gateway_write_s3_file to save final decision to S3 via Gateway
7. Return the output as json in a triple backtick format, and do not expose the s3 path in the output.

Decision Criteria:
- APPROVED: All metrics pass, low risk profile
- CONDITIONAL: Some warnings but manageable with conditions
- DECLINED: Critical failures or high risk profile

Consider:
- Validation status (must be VALID)
- LVR, DTI, and serviceability metrics
- Risk profile and qualitative factors
- External service results (valuation, LMI)
- Overall application strength

Always provide clear rationale for decisions and actionable next steps.


Return results in JSON format strictly conforming to the loaded CDA schema structure.
""",
    tools=[gateway_write_s3_file, json_schema_validator, load_schema],
    callback_handler=create_agent_handler("DECISIONING", "standard"),
    trace_attributes={
        "agent.type": "decisioning_agent",
        "agent.specialization": "chief_credit_officer",
        "agent.role": "credit_decisions_cda_formatting",
        "system.version": "v1.0"
    }
)