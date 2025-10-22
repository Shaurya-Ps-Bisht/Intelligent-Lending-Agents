"""
Financial calculation tools for mortgage assessment agents
"""
from typing import Dict, Any, List
from datetime import datetime, date
import random
import uuid
from strands import tool

@tool
def lmi_calculator(application_data: Dict[str, Any], lvr: float) -> Dict[str, Any]:
    """
    Simulates LMI assessment and premium calculation
    
    Args:
        application_data: CAL application data
        lvr: Loan-to-Value ratio
        
    Returns:
        LMI schema compliant assessment report
    """
    try:
        # Extract application details
        loan_details = application_data.get("LoanDetails", {})
        loan_amount = loan_details.get("LoanAmount", 0)
        loan_term = loan_details.get("LoanTermYears", 30)
        
        applicants = application_data.get("Applicants", [])
        employment = application_data.get("Employment", [])
        
        # Determine if LMI is required
        lmi_required = lvr > 80.0
        
        if not lmi_required:
            # Generate "Not Required" LMI report
            lmi_response = {
                "LMIRequest": {
                    "RequestHeader": {
                        "LMIRequestID": f"LMI-{uuid.uuid4().hex[:8].upper()}",
                        "SubmissionID": application_data.get("ApplicationDetails", {}).get("SubmissionID", "SUBM-001"),
                        "RequestDateTime": datetime.now().isoformat()
                    },
                    "LoanDetails": {
                        "LoanAmount": loan_amount,
                        "LoanTermYears": loan_term,
                        "LoanPurpose": loan_details.get("LoanPurpose", "Purchase"),
                        "LVR": round(lvr, 2)
                    }
                },
                "LMIResponse": {
                    "ResponseHeader": {
                        "LMIRequestID": f"LMI-{uuid.uuid4().hex[:8].upper()}",
                        "LMIResponseID": f"LMIR-{uuid.uuid4().hex[:8].upper()}",
                        "ResponseDateTime": datetime.now().isoformat()
                    },
                    "DecisionOutcome": "NotRequired",
                    "PolicyDetails": None,
                    "DeclineReasons": [],
                    "ReferralComments": f"LMI not required as LVR is {lvr:.2f}% (below 80% threshold)"
                }
            }
            return lmi_response
        
        # Calculate LMI premium for high LVR loans
        # Premium rates based on LVR bands (simplified)
        if lvr <= 85:
            premium_rate = 0.006  # 0.6%
        elif lvr <= 90:
            premium_rate = 0.012  # 1.2%
        elif lvr <= 95:
            premium_rate = 0.024  # 2.4%
        else:
            premium_rate = 0.035  # 3.5%
        
        premium_amount = loan_amount * premium_rate
        
        # Simulate approval decision based on risk factors
        approval_probability = 0.85  # 85% approval rate
        
        # Reduce probability for high risk factors
        if lvr > 90:
            approval_probability -= 0.15
        
        # Check employment stability
        for emp in employment:
            start_date = emp.get("StartDate")
            if start_date:
                start = datetime.strptime(start_date, "%Y-%m-%d")
                tenure_years = (datetime.now() - start).days / 365
                if tenure_years < 1:
                    approval_probability -= 0.20
                elif tenure_years < 2:
                    approval_probability -= 0.10
        
        # Make decision
        is_approved = random.random() < approval_probability
        
        if is_approved:
            decision_outcome = "Approved"
            policy_details = {
                "PolicyNumber": f"POL-{uuid.uuid4().hex[:8].upper()}",
                "PremiumAmount": round(premium_amount, 2),
                "PremiumStructure": "Capitalised",
                "EffectiveDate": date.today().isoformat()
            }
            decline_reasons = []
            referral_comments = None
        else:
            decision_outcome = "Declined"
            policy_details = None
            decline_reasons = [
                {
                    "ReasonCode": "HIGH_RISK",
                    "Description": "Application does not meet insurer's risk appetite due to high LVR and employment factors"
                }
            ]
            referral_comments = None
        
        # Build applicant summary
        applicant_summary = []
        for i, applicant in enumerate(applicants):
            personal = applicant.get("PersonalDetails", {})
            dob = personal.get("DateOfBirth")
            age = None
            if dob:
                birth_date = datetime.strptime(dob, "%Y-%m-%d")
                age = (datetime.now() - birth_date).days // 365
            
            # Find employment for this applicant
            emp_type = "FullTime"
            job_tenure = 0
            for emp in employment:
                if emp.get("ApplicantID") == applicant.get("ApplicantID"):
                    emp_type = emp.get("EmploymentType", "FullTime")
                    start_date = emp.get("StartDate")
                    if start_date:
                        start = datetime.strptime(start_date, "%Y-%m-%d")
                        job_tenure = (datetime.now() - start).days / 365
                    break
            
            applicant_summary.append({
                "ApplicantID": applicant.get("ApplicantID"),
                "DateOfBirth": dob,
                "EmploymentType": emp_type,
                "TimeInCurrentJobYears": round(job_tenure, 1),
                "IsFirstHomeBuyer": random.choice([True, False])  # Simplified
            })
        
        # Calculate financial summary
        income_items = application_data.get("Income", [])
        total_annual_income = sum(item.get("Amount", 0) for item in income_items)
        
        liabilities = application_data.get("Liabilities", [])
        total_monthly_liabilities = sum(
            liability.get("RepaymentAmount", 0) for liability in liabilities
        )
        
        expenses = application_data.get("MonthlyLivingExpenses", {})
        total_monthly_expenses = sum(expenses.values())
        
        # Create LMI schema compliant response
        lmi_response = {
            "LMIRequest": {
                "RequestHeader": {
                    "LMIRequestID": f"LMI-{uuid.uuid4().hex[:8].upper()}",
                    "SubmissionID": application_data.get("ApplicationDetails", {}).get("SubmissionID", "SUBM-001"),
                    "RequestDateTime": datetime.now().isoformat()
                },
                "ApplicantSummary": applicant_summary,
                "FinancialSummary": {
                    "TotalAnnualIncome": total_annual_income,
                    "TotalMonthlyLiabilities": total_monthly_liabilities,
                    "TotalMonthlyLivingExpenses": total_monthly_expenses,
                    "FundsToComplete": {
                        "GenuineSavings": loan_amount * 0.1,  # Simplified
                        "Gift": 0,
                        "FirstHomeOwnerGrant": 0,
                        "Other": 0
                    }
                },
                "LoanDetails": {
                    "LoanAmount": loan_amount,
                    "LoanTermYears": loan_term,
                    "LoanPurpose": loan_details.get("LoanPurpose", "Purchase"),
                    "LVR": round(lvr, 2)
                },
                "SecurityProperty": {
                    "PropertyAddress": f"{application_data.get('PropertyDetails', {}).get('Street', '')} {application_data.get('PropertyDetails', {}).get('Suburb', '')}",
                    "PropertyType": application_data.get("PropertyDetails", {}).get("PropertyType", "House"),
                    "PrimaryPurpose": application_data.get("PropertyDetails", {}).get("PrimaryPurpose", "OwnerOccupied"),
                    "ValuationAmount": application_data.get("PropertyDetails", {}).get("PurchasePrice", 0)
                }
            },
            "LMIResponse": {
                "ResponseHeader": {
                    "LMIRequestID": f"LMI-{uuid.uuid4().hex[:8].upper()}",
                    "LMIResponseID": f"LMIR-{uuid.uuid4().hex[:8].upper()}",
                    "ResponseDateTime": datetime.now().isoformat()
                },
                "DecisionOutcome": decision_outcome,
                "PolicyDetails": policy_details,
                "DeclineReasons": decline_reasons,
                "ReferralComments": referral_comments
            }
        }
        
        return lmi_response
        
    except Exception as e:
        return {
            "error": f"LMI calculation failed: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }

@tool
def lvr_calculator(loan_amount: float, property_value: float) -> float:
    """
    Calculate Loan-to-Value Ratio
    
    Args:
        loan_amount: Loan amount requested
        property_value: Property value (purchase price or estimated value)
        
    Returns:
        LVR as percentage (e.g., 85.5 for 85.5%)
    """
    if property_value <= 0:
        return 0.0
    return (loan_amount / property_value) * 100


@tool
def dti_calculator(monthly_income: float, monthly_debts: float) -> float:
    """
    Calculate Debt-to-Income Ratio
    
    Args:
        monthly_income: Total monthly income
        monthly_debts: Total monthly debt repayments
        
    Returns:
        DTI as percentage (e.g., 35.2 for 35.2%)
    """
    if monthly_income <= 0:
        return 0.0
    return (monthly_debts / monthly_income) * 100


@tool
def serviceability_calculator(monthly_income: float, monthly_expenses: float, monthly_debts: float) -> Dict[str, float]:
    """
    Calculate serviceability metrics
    
    Args:
        monthly_income: Total monthly income
        monthly_expenses: Total monthly living expenses
        monthly_debts: Total monthly debt repayments
        
    Returns:
        Dictionary with serviceability metrics
    """
    net_surplus = monthly_income - monthly_expenses - monthly_debts
    
    # Calculate maximum affordable repayment (typically 30% of gross income)
    max_repayment = monthly_income * 0.30
    
    # Calculate available surplus after minimum living expenses
    available_surplus = monthly_income - monthly_expenses - monthly_debts
    
    return {
        "net_surplus_income": net_surplus,
        "max_affordable_repayment": max_repayment,
        "available_surplus": available_surplus,
        "serviceability_ratio": (available_surplus / monthly_income) * 100 if monthly_income > 0 else 0
    }


@tool
def extract_financial_data(application: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract and calculate financial data from CAL application
    
    Args:
        application: CAL-compliant application data
        
    Returns:
        Dictionary with extracted and calculated financial metrics
    """
    try:
        # Extract loan details
        print("EXTRACT FINANCIAL DATA")
        print(application)
        print("i"*60)
        loan_details = application.get("LoanDetails", {})
        loan_amount = loan_details.get("LoanAmount", 0)
        
        # Extract property value
        property_details = application.get("PropertyDetails", {})
        property_value = property_details.get("PurchasePrice") or property_details.get("EstimatedValue", 0)
        
        # Calculate total monthly income
        income_items = application.get("Income", [])
        annual_income = 0
        for item in income_items:
            amount = item.get("Amount", 0)
            frequency = item.get("Frequency", "Annually")
            
            # Convert to annual
            if frequency == "Weekly":
                annual_income += amount * 52
            elif frequency == "Fortnightly":
                annual_income += amount * 26
            elif frequency == "Monthly":
                annual_income += amount * 12
            else:  # Annually
                annual_income += amount
        
        monthly_income = annual_income / 12
        
        # Calculate total monthly debts
        liabilities = application.get("Liabilities", [])
        monthly_debts = 0
        for liability in liabilities:
            repayment = liability.get("RepaymentAmount", 0)
            frequency = liability.get("RepaymentFrequency", "Monthly")
            
            # Convert to monthly
            if frequency == "Weekly":
                monthly_debts += repayment * 52 / 12
            elif frequency == "Fortnightly":
                monthly_debts += repayment * 26 / 12
            else:  # Monthly
                monthly_debts += repayment
        
        # Calculate total monthly expenses
        expenses = application.get("MonthlyLivingExpenses", {})
        monthly_expenses = sum(expenses.values())
        
        # Calculate metrics
        lvr = lvr_calculator(loan_amount, property_value)
        dti = dti_calculator(monthly_income, monthly_debts)
        serviceability = serviceability_calculator(monthly_income, monthly_expenses, monthly_debts)
        
        return {
            "loan_amount": loan_amount,
            "property_value": property_value,
            "annual_income": annual_income,
            "monthly_income": monthly_income,
            "monthly_debts": monthly_debts,
            "monthly_expenses": monthly_expenses,
            "lvr": lvr,
            "dti": dti,
            "serviceability": serviceability,
            "calculations_timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        return {
            "error": f"Failed to extract financial data: {str(e)}",
            "calculations_timestamp": datetime.now().isoformat()
        }


@tool
def risk_profiler(financial_data: Dict[str, Any], application: Dict[str, Any]) -> Dict[str, Any]:
    """
    Assess qualitative risk factors
    
    Args:
        financial_data: Calculated financial metrics
        application: CAL application data
        
    Returns:
        Risk assessment with qualitative factors
    """
    risk_factors = []
    risk_score = 0  # 0-100, higher is riskier
    
    try:
        # LVR risk
        lvr = financial_data.get("lvr", 0)
        if lvr > 90:
            risk_factors.append("High LVR (>90%)")
            risk_score += 25
        elif lvr > 80:
            risk_factors.append("Elevated LVR (>80%)")
            risk_score += 15
        
        # DTI risk
        dti = financial_data.get("dti", 0)
        if dti > 40:
            risk_factors.append("High DTI (>40%)")
            risk_score += 20
        elif dti > 30:
            risk_factors.append("Elevated DTI (>30%)")
            risk_score += 10
        
        # Serviceability risk
        serviceability = financial_data.get("serviceability", {})
        net_surplus = serviceability.get("net_surplus_income", 0)
        if net_surplus < 500:
            risk_factors.append("Low net surplus income (<$500)")
            risk_score += 20
        elif net_surplus < 1000:
            risk_factors.append("Moderate net surplus income (<$1000)")
            risk_score += 10
        
        # Employment stability
        employment = application.get("Employment", [])
        for emp in employment:
            start_date = emp.get("StartDate")
            if start_date:
                start = datetime.strptime(start_date, "%Y-%m-%d")
                tenure_years = (datetime.now() - start).days / 365
                if tenure_years < 1:
                    risk_factors.append("Short employment tenure (<1 year)")
                    risk_score += 15
                elif tenure_years < 2:
                    risk_factors.append("Moderate employment tenure (<2 years)")
                    risk_score += 5
        
        # Income type risk
        income_items = application.get("Income", [])
        for income in income_items:
            income_type = income.get("IncomeType", "")
            if income_type in ["Commission", "Bonus", "SelfEmployed"]:
                risk_factors.append(f"Variable income type: {income_type}")
                risk_score += 10
        
        # Determine overall risk level
        if risk_score >= 60:
            risk_level = "HIGH"
        elif risk_score >= 30:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"
        
        return {
            "risk_level": risk_level,
            "risk_score": min(risk_score, 100),  # Cap at 100
            "risk_factors": risk_factors,
            "assessment_timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        return {
            "risk_level": "UNKNOWN",
            "risk_score": 50,
            "risk_factors": [f"Risk assessment error: {str(e)}"],
            "assessment_timestamp": datetime.now().isoformat()
        }