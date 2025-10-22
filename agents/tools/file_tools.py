"""
File handling tools for mortgage assessment agents
"""
import json
import os
from typing import Dict, Any
from strands import tool


@tool
def file_reader(file_path: str) -> Dict[str, Any]:
    """
    Reads JSON file from the given path
    
    Args:
        file_path: Path to the JSON file
        
    Returns:
        Dictionary containing the JSON data
        
    Raises:
        FileNotFoundError: If file doesn't exist
        json.JSONDecodeError: If file is not valid JSON
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data
    except json.JSONDecodeError as e:
        raise json.JSONDecodeError(f"Invalid JSON in file {file_path}: {str(e)}", e.doc, e.pos)


@tool
def write_json_file(data: Dict[str, Any], file_path: str) -> bool:
    """
    Writes dictionary data to JSON file
    
    Args:
        data: Dictionary to write
        file_path: Path where to write the file
        
    Returns:
        True if successful
    """
    try:
        # Create directory if it doesn't exist
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"Error writing file {file_path}: {str(e)}")
        return False