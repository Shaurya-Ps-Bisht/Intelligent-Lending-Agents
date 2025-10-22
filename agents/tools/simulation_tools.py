"""
External service simulation tools for mortgage assessment agents
"""
import random
from typing import Dict, Any
from datetime import datetime, date, timedelta
import uuid
from strands import tool


@tool
def avm_simulator(property_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Simulates Automated Valuation Model (AVM) for property valuation
    
    Args:
        property_data: Property details from CAL application
        
    Returns:
        VAL schema compliant valuation report
    """
    try:
        # Extract property details
        street = property_data.get("Street", "Unknown Address")
        suburb = property_data.get("Suburb", "Unknown Suburb")
        state = property_data.get("State", "NSW")
        postcode = property_data.get("Postcode", "0000")
        property_type = property_data.get("PropertyType", "House")
        purchase_price = property_data.get("PurchasePrice") or property_data.get("EstimatedValue", 500000)
        
        # Generate realistic valuation with variance
        # Apply 5-15% variance based on property type and market conditions
        if property_type == "House":
            variance_range = (-0.10, 0.15)  # Houses can vary more
        elif property_type == "Unit_Apartment":
            variance_range = (-0.08, 0.12)  # Units more stable
        else:
            variance_range = (-0.12, 0.18)  # Other types more variable
        
        variance = random.uniform(*variance_range)
        market_value = purchase_price * (1 + variance)
        market_value = round(market_value, -3)  # Round to nearest $1000
        
        # Generate comparable sales
        comparables = []
        for i in range(3):
            comp_variance = random.uniform(-0.15, 0.15)
            comp_price = purchase_price * (1 + comp_variance)
            comp_price = round(comp_price, -3)
            
            # Generate sale date (last 6 months)
            days_ago = random.randint(30, 180)
            sale_date = datetime.now().date() - timedelta(days=days_ago)
            
            comparables.append({
                "PropertyAddress": f"{random.randint(1, 99)} {suburb} Street, {suburb}, {state}",
                "SaleDate": sale_date.isoformat(),
                "SalePrice": comp_price
            })
        
        # Generate property assessment details
        bedrooms = random.randint(2, 5) if property_type in ["House", "Townhouse"] else random.randint(1, 3)
        bathrooms = random.randint(1, min(bedrooms, 3))
        parking = random.randint(1, 3) if property_type != "Unit_Apartment" else random.randint(0, 2)
        land_area = random.randint(300, 800) if property_type == "House" else None
        
        conditions = ["Excellent", "Good", "Average", "Fair"]
        condition = random.choices(conditions, weights=[10, 40, 35, 15])[0]
        
        # Generate risk factors
        risk_analysis = {
            "InFloodZone": random.choice([True, False]) if random.random() < 0.1 else False,
            "InBushfireZone": random.choice([True, False]) if random.random() < 0.15 else False,
            "EvidenceOfStructuralIssues": random.choice([True, False]) if random.random() < 0.05 else False,
            "ZoningIssues": random.choice([True, False]) if random.random() < 0.03 else False,
            "GeneralComments": f"Property is in {condition.lower()} condition. Market conditions are stable."
        }
        
        # Create VAL schema compliant response
        val_response = {
            "ValuationRequest": {
                "RequestHeader": {
                    "ValuationRequestID": f"VAL-{uuid.uuid4().hex[:8].upper()}",
                    "SubmissionID": "SUBM-001",  # This should come from the application
                    "RequestDateTime": datetime.now().isoformat()
                },
                "PropertyToValue": {
                    "Street": street,
                    "Suburb": suburb,
                    "State": state,
                    "Postcode": postcode
                },
                "ValuationInstructions": {
                    "ValuationTypeRequired": "AutomatedValuationModel_AVM",
                    "RequiredByDate": date.today().isoformat()
                },
                "LoanContext": {
                    "PurchasePrice": purchase_price,
                    "BorrowerEstimatedValue": purchase_price
                }
            },
            "ValuationResponse": {
                "ResponseHeader": {
                    "ValuationRequestID": f"VAL-{uuid.uuid4().hex[:8].upper()}",
                    "ReportReferenceID": f"RPT-{uuid.uuid4().hex[:8].upper()}",
                    "CompletionDateTime": datetime.now().isoformat()
                },
                "ValuationOutcome": {
                    "MarketValue": market_value,
                    "ValuationDate": date.today().isoformat(),
                    "ValuerName": "AVM System",
                    "ValuationFirm": "Digital Valuations Pty Ltd"
                },
                "PropertyAssessment": {
                    "PropertyType": property_type,
                    "LandAreaSquareMetres": land_area,
                    "Bedrooms": bedrooms,
                    "Bathrooms": bathrooms,
                    "ParkingSpaces": parking,
                    "OverallCondition": condition,
                    "Construction": "Brick Veneer with Tile Roof"
                },
                "ComparableSales": comparables,
                "RiskAnalysis": risk_analysis
            }
        }
        
        return val_response
        
    except Exception as e:
        return {
            "error": f"AVM simulation failed: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }


