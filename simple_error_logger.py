"""
Simple Error Logger for VisualStruct

This module provides a minimal, straightforward way to log errors to a file.
"""

import os
import json
import datetime
import traceback
import logging

# Set up basic logging configuration
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Create logs directory if it doesn't exist
LOGS_DIR = "logs"
os.makedirs(LOGS_DIR, exist_ok=True)

# Path to the error log file
ERROR_LOG_FILE = os.path.join(LOGS_DIR, "error_log.json")


def log_error(error, context=None):
    """
    Log an error to the error log file
    
    Args:
        error: Exception or error string
        context: Additional context information (dict)
    """
    try:
        # Get the current timestamp
        timestamp = datetime.datetime.now().isoformat()
        
        # Format the error data
        error_data = {
            "timestamp": timestamp,
            "error": str(error),
            "traceback": traceback.format_exc() if isinstance(error, Exception) else None,
            "context": context or {}
        }
        
        # Load existing errors
        errors = []
        if os.path.exists(ERROR_LOG_FILE):
            try:
                with open(ERROR_LOG_FILE, 'r') as f:
                    errors = json.load(f)
            except json.JSONDecodeError:
                # If the file is corrupted, start with an empty list
                errors = []
        
        # Add new error
        errors.append(error_data)
        
        # Write errors back to file
        with open(ERROR_LOG_FILE, 'w') as f:
            json.dump(errors, f, indent=2)
            
        logger.error(f"Error logged: {str(error)}")
        
    except Exception as e:
        # If logging fails, at least print to console
        logger.error(f"Failed to log error: {str(e)}")
        logger.error(f"Original error: {str(error)}")


def get_errors(limit=100):
    """
    Get the most recent errors from the log file
    
    Args:
        limit (int): Maximum number of errors to return
        
    Returns:
        list: List of error dictionaries
    """
    if not os.path.exists(ERROR_LOG_FILE):
        return []
        
    try:
        with open(ERROR_LOG_FILE, 'r') as f:
            errors = json.load(f)
            
        # Return the most recent errors (up to the limit)
        return errors[-limit:]
    except Exception as e:
        logger.error(f"Failed to read error log: {str(e)}")
        return []


def clear_errors():
    """
    Clear all errors from the log file
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        with open(ERROR_LOG_FILE, 'w') as f:
            json.dump([], f)
        return True
    except Exception as e:
        logger.error(f"Failed to clear error log: {str(e)}")
        return False