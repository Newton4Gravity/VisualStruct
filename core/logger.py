import os
import json
import logging
from datetime import datetime

# Configure standard logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)

# Create logs directory if it doesn't exist
os.makedirs('logs', exist_ok=True)

def log_event(event_type, details=None, filename="processing_log.json"):
    """
    Log an event to a JSON file for tracking and debugging.
    
    Args:
        event_type (str): Type of event (e.g., 'upload', 'processing', 'error')
        details (dict, optional): Additional event details
        filename (str): Name of the log file
    """
    log_path = os.path.join('logs', filename)
    
    # Create the event structure
    event = {
        "timestamp": datetime.now().isoformat(),
        "type": event_type
    }
    
    if details:
        event.update(details)
    
    # Load existing logs if file exists
    logs = []
    if os.path.exists(log_path):
        try:
            with open(log_path, 'r') as file:
                logs = json.load(file)
        except json.JSONDecodeError:
            # If file is corrupted, start fresh
            logs = []
    
    # Append new event
    logs.append(event)
    
    # Write back to file
    with open(log_path, 'w') as file:
        json.dump(logs, file, indent=2)
    
    # Also log to standard logging
    logging.info(f"{event_type}: {details if details else ''}")

def log_processing_step(step_name, image_path=None, metadata=None):
    """
    Log a processing step with additional metadata.
    
    Args:
        step_name (str): Name of the processing step
        image_path (str, optional): Path to the related image
        metadata (dict, optional): Additional metadata about the step
    """
    details = {
        "step": step_name
    }
    
    if image_path:
        details["image_path"] = image_path
    
    if metadata:
        details["metadata"] = metadata
    
    log_event("processing_step", details)

def log_error(error_message, source=None, exception=None):
    """
    Log an error event.
    
    Args:
        error_message (str): Description of the error
        source (str, optional): Source of the error (e.g., module name)
        exception (Exception, optional): The exception object if available
    """
    details = {
        "message": error_message
    }
    
    if source:
        details["source"] = source
    
    if exception:
        details["exception"] = str(exception)
    
    log_event("error", details)
    
    # Also log to standard error logger
    logging.error(f"{error_message} - {source if source else ''}: {exception if exception else ''}")

def get_recent_logs(count=10, filename="processing_log.json"):
    """
    Get the most recent log events.
    
    Args:
        count (int): Number of most recent logs to return
        filename (str): Name of the log file
        
    Returns:
        list: Most recent log events
    """
    log_path = os.path.join('logs', filename)
    
    if not os.path.exists(log_path):
        return []
    
    try:
        with open(log_path, 'r') as file:
            logs = json.load(file)
            return logs[-count:] if logs else []
    except:
        return []