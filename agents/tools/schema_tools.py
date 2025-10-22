"""
Schema validation tools for mortgage assessment agents
"""
import json
import jsonschema
from typing import Dict, Any, List
from strands import tool
from .file_tools import file_reader


@tool
def load_schema(schema_path: str) -> Dict[str, Any]:
    """
    Load and return a JSON schema for reference during generation
    
    Args:
        schema_path: Path to schema file (e.g., "schemas/cda.json")
        
    Returns:
        Dictionary containing the loaded schema
    """
    try:
        schema_content = file_reader(schema_path)
        if isinstance(schema_content, str):
            schema = json.loads(schema_content)
        else:
            schema = schema_content
            
        return {
            "success": True,
            "schema": schema,
            "schema_path": schema_path,
            "title": schema.get("title", "Unknown Schema"),
            "description": schema.get("description", "No description available")
        }
        
    except FileNotFoundError:
        return {
            "success": False,
            "error": f"Schema file not found: {schema_path}",
            "schema": None
        }
    except json.JSONDecodeError as e:
        return {
            "success": False,
            "error": f"Invalid JSON in schema file: {e}",
            "schema": None
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error loading schema: {str(e)}",
            "schema": None
        }


@tool
def json_schema_validator(data: Dict[str, Any], schema_path: str) -> Dict[str, Any]:
    """
    Validates data against JSON schema
    
    Args:
        data: Data to validate
        schema_path: Path to schema file
        
    Returns:
        Dictionary with validation results
    """
    try:
        # Load schema
        schema_content = file_reader(schema_path)
        if isinstance(schema_content, str):
            schema = json.loads(schema_content)
        else:
            schema = schema_content
        
        # Validate data against schema
        jsonschema.validate(instance=data, schema=schema)
        
        return {
            "valid": True,
            "errors": [],
            "schema_used": schema_path
        }
        
    except jsonschema.ValidationError as e:
        return {
            "valid": False,
            "errors": [f"Schema validation error: {e.message} at path: {'.'.join(str(x) for x in e.absolute_path)}"],
            "schema_used": schema_path
        }
    except FileNotFoundError:
        return {
            "valid": False,
            "errors": [f"Schema file not found: {schema_path}"],
            "schema_used": schema_path
        }
    except Exception as e:
        return {
            "valid": False,
            "errors": [f"Validation error: {str(e)}"],
            "schema_used": schema_path
        }


@tool
def business_rules_checker(application: Dict[str, Any]) -> Dict[str, Any]:
    """
    Checks business rules for mortgage application
    
    Args:
        application: CAL-compliant application data
        
    Returns:
        Dictionary with business rule validation results
    """
    errors = []
    warnings = []
    
    try:
        # Check applicant age (must be 18+)
        applicants = application.get("Applicants", [])
        for applicant in applicants:
            personal_details = applicant.get("PersonalDetails", {})
            dob = personal_details.get("DateOfBirth")
            if dob:
                from datetime import datetime
                birth_date = datetime.strptime(dob, "%Y-%m-%d")
                age = (datetime.now() - birth_date).days // 365
                if age < 18:
                    errors.append(f"Applicant {applicant.get('ApplicantID')} is under 18 years old")
                elif age > 70:
                    warnings.append(f"Applicant {applicant.get('ApplicantID')} is over 70 years old")
        
        # Check loan amount (must be positive and reasonable)
        loan_details = application.get("LoanDetails", {})
        loan_amount = loan_details.get("LoanAmount", 0)
        if loan_amount <= 0:
            errors.append("Loan amount must be positive")
        elif loan_amount < 50000:
            warnings.append("Loan amount is unusually low (< $50,000)")
        elif loan_amount > 5000000:
            warnings.append("Loan amount is unusually high (> $5,000,000)")
        
        # Check property value vs loan amount
        property_details = application.get("PropertyDetails", {})
        purchase_price = property_details.get("PurchasePrice") or property_details.get("EstimatedValue", 0)
        if purchase_price > 0 and loan_amount > 0:
            lvr = (loan_amount / purchase_price) * 100
            if lvr > 95:
                errors.append(f"LVR too high: {lvr:.1f}% (max 95%)")
            elif lvr > 90:
                warnings.append(f"High LVR: {lvr:.1f}% (requires LMI)")
        
        # Check income declared
        income_items = application.get("Income", [])
        total_income = sum(item.get("Amount", 0) for item in income_items)
        if total_income <= 0:
            errors.append("No income declared")
        elif total_income < 30000:
            warnings.append("Low annual income declared (< $30,000)")
        
        # Check required fields
        required_sections = ["ApplicationDetails", "Applicants", "LoanDetails", "PropertyDetails"]
        for section in required_sections:
            if section not in application:
                errors.append(f"Missing required section: {section}")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "rules_checked": [
                "applicant_age",
                "loan_amount_positive",
                "loan_amount_reasonable",
                "lvr_limits",
                "income_declared",
                "required_sections"
            ]
        }
        
    except Exception as e:
        return {
            "valid": False,
            "errors": [f"Business rules check failed: {str(e)}"],
            "warnings": [],
            "rules_checked": []
        }