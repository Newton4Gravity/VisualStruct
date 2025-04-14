"""
Error logger module for VisualStruct
Handles logging and tracking errors across the application
"""

import os
import json
import logging
import datetime
from logging.handlers import RotatingFileHandler

# Configure base logging
logging.basicConfig(level=logging.DEBUG)

# Create logs directory if it doesn't exist
os.makedirs("logs", exist_ok=True)

# Set up specialized loggers
api_logger = logging.getLogger('api')
js_logger = logging.getLogger('js')
ocr_logger = logging.getLogger('ocr')
vision_logger = logging.getLogger('vision')
core_logger = logging.getLogger('core')

# Configure handlers
def setup_logger(logger, log_file, level=logging.INFO):
    """Configure a logger with file and console handlers"""
    # File handler with rotation (max 5MB, keep 3 backups)
    file_handler = RotatingFileHandler(
        os.path.join("logs", log_file),
        maxBytes=5*1024*1024,
        backupCount=3
    )
    
    # Format for log entries
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    file_handler.setFormatter(formatter)
    
    # Add handlers to logger
    logger.addHandler(file_handler)
    logger.setLevel(level)
    
    return logger

# Initialize all loggers
setup_logger(api_logger, 'api_errors.log')
setup_logger(js_logger, 'javascript_errors.log')
setup_logger(ocr_logger, 'ocr_errors.log')
setup_logger(vision_logger, 'vision_errors.log')
setup_logger(core_logger, 'core_errors.log')

# General application logger
app_logger = setup_logger(logging.getLogger('app'), 'app.log')

def log_error(error_type, error_message, details=None, source_file=None, stack=None):
    """
    Log errors with structured information
    
    Args:
        error_type (str): Category of error (api, js, ocr, etc.)
        error_message (str): Main error message
        details (dict, optional): Additional error details
        source_file (str, optional): File where error occurred
        stack (str, optional): Stack trace if available
    """
    # Select the appropriate logger
    logger = {
        'api': api_logger,
        'js': js_logger,
        'ocr': ocr_logger,
        'vision': vision_logger,
        'core': core_logger
    }.get(error_type.lower(), app_logger)
    
    # Build error details
    error_data = {
        'message': error_message,
        'timestamp': datetime.datetime.now().isoformat(),
        'source_file': source_file,
        'details': details or {}
    }
    
    if stack:
        error_data['stack'] = stack
    
    # Log in structured format
    logger.error(json.dumps(error_data))
    
    # Also save to errors.json for frontend access
    save_error_for_frontend(error_type, error_data)
    
    return error_data

def save_error_for_frontend(error_type, error_data):
    """Save recent errors to a JSON file for frontend access"""
    error_file = os.path.join("logs", "recent_errors.json")
    
    # Initialize or load existing errors
    if os.path.exists(error_file):
        try:
            with open(error_file, 'r') as f:
                errors = json.load(f)
        except json.JSONDecodeError:
            errors = {'errors': []}
    else:
        errors = {'errors': []}
    
    # Add new error but keep only last 50
    errors['errors'].append({
        'type': error_type,
        **error_data
    })
    errors['errors'] = errors['errors'][-50:]
    
    # Write back to file
    with open(error_file, 'w') as f:
        json.dump(errors, f, indent=2)

def log_js_error(error_message, url=None, line=None, stack=None):
    """Special function for logging JavaScript errors"""
    details = {
        'url': url,
        'line': line
    }
    return log_error('js', error_message, details, source_file=url, stack=stack)

def get_recent_errors(error_type=None, limit=10):
    """
    Get recent errors for analysis
    
    Args:
        error_type (str, optional): Filter by error type
        limit (int, optional): Maximum number of errors to return
        
    Returns:
        list: Recent errors
    """
    error_file = os.path.join("logs", "recent_errors.json")
    
    if not os.path.exists(error_file):
        return []
    
    try:
        with open(error_file, 'r') as f:
            errors = json.load(f)
            
        if error_type:
            filtered = [e for e in errors['errors'] if e.get('type') == error_type]
            return filtered[:limit]
        
        return errors['errors'][:limit]
    except Exception as e:
        app_logger.error(f"Error reading error log: {str(e)}")
        return []