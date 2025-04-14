"""
Error logging module for VisualStruct

This module provides functionality to log errors from the client and server sides.
"""
import os
import json
import datetime
import traceback
import logging
import secrets
from flask import request, jsonify, render_template, Blueprint, session, redirect, url_for
from functools import wraps

logger = logging.getLogger('VisualStruct.ErrorLogger')
ERROR_LOG_DIR = "logs"
ERROR_LOG_FILE = os.path.join(ERROR_LOG_DIR, "error_log.json")
ERROR_SUMMARY_FILE = os.path.join(ERROR_LOG_DIR, "error_summary.json")

# Initialize error log directory
os.makedirs(ERROR_LOG_DIR, exist_ok=True)

# Admin secret for developer access (normally would use environment variable)
ADMIN_SECRET = os.environ.get('ADMIN_SECRET', 'devmode_secret_key')

def developer_only(f):
    """Decorator to limit access to error logs to developers only"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Check for developer secret in query parameter
        if request.args.get('dev_key') != ADMIN_SECRET:
            return jsonify({"error": "Access denied. Developer permissions required."}), 403
        return f(*args, **kwargs)
    return decorated_function

def setup_error_logging_routes(app):
    """
    Set up error logging routes for Flask app
    
    Args:
        app: Flask application
    """
    # Create a blueprint for error logging routes
    error_routes = Blueprint('error_routes', __name__)
    
    @error_routes.route('/log-client-error', methods=['POST'])
    def log_client_error():
        """
        Endpoint to log client-side errors
        
        Returns:
            JSON response
        """
        try:
            error_data = request.get_json()
            
            if not error_data:
                return jsonify({"status": "error", "message": "No error data provided"}), 400
            
            # Add source
            error_data["source"] = "client"
            
            # Add request info
            error_data["request"] = {
                "ip": request.remote_addr,
                "user_agent": request.headers.get("User-Agent", "Unknown"),
                "referrer": request.headers.get("Referer", "Unknown"),
                "endpoint": request.headers.get("X-Original-URL", request.path)
            }
            
            # Record the error
            record_error(error_data, source="client")
            
            # Update error summary
            update_error_summary(error_data)
            
            return jsonify({"status": "success", "message": "Error logged successfully"})
            
        except Exception as e:
            logger.error(f"Error logging client error: {str(e)}")
            return jsonify({"status": "error", "message": f"Failed to log error: {str(e)}"}), 500
    
    @error_routes.route('/view-errors')
    @developer_only
    def view_errors():
        """
        View error logs in the browser (admin only)
        
        Returns:
            HTML page with error logs
        """
        try:
            # Load errors from file
            errors = load_errors()
            summary = get_error_summary()
            
            # Render template
            return render_template('error_logs.html', errors=errors, summary=summary)
            
        except Exception as e:
            logger.error(f"Error viewing error logs: {str(e)}")
            return jsonify({"status": "error", "message": f"Failed to view error logs: {str(e)}"}), 500
    
    @error_routes.route('/clear-error-logs', methods=['POST'])
    @developer_only
    def clear_error_logs():
        """
        Clear error logs (admin only)
        
        Returns:
            JSON response
        """
        try:
            # Initialize empty error log
            with open(ERROR_LOG_FILE, 'w') as f:
                json.dump([], f)
                
            # Reset summary
            with open(ERROR_SUMMARY_FILE, 'w') as f:
                json.dump({
                    "total_errors": 0,
                    "client_errors": 0,
                    "server_errors": 0,
                    "last_error": None,
                    "error_types": {},
                    "error_endpoints": {}
                }, f)
                
            return jsonify({"status": "success", "message": "Error logs cleared successfully"})
            
        except Exception as e:
            logger.error(f"Error clearing error logs: {str(e)}")
            return jsonify({"status": "error", "message": f"Failed to clear error logs: {str(e)}"}), 500
    
    # Register the blueprint
    app.register_blueprint(error_routes)
    
    # Set up error handler for 500 errors
    @app.errorhandler(500)
    def handle_500_error(e):
        try:
            error_data = {
                "type": "server_error",
                "code": 500,
                "message": str(e),
                "endpoint": request.path,
                "method": request.method,
                "stack": traceback.format_exc(),
                "source": "server"
            }
            record_error(error_data, source="server")
            update_error_summary(error_data)
        except Exception as log_error:
            logger.error(f"Failed to log 500 error: {str(log_error)}")
        
        return jsonify({"error": "Internal Server Error", "detail": str(e)}), 500

    # Set up error handler for 404 errors
    @app.errorhandler(404)
    def handle_404_error(e):
        try:
            error_data = {
                "type": "not_found",
                "code": 404,
                "message": str(e),
                "endpoint": request.path,
                "method": request.method,
                "source": "server"
            }
            record_error(error_data, source="server")
            update_error_summary(error_data)
        except Exception as log_error:
            logger.error(f"Failed to log 404 error: {str(log_error)}")
        
        return jsonify({"error": "Not Found", "detail": f"The requested URL {request.path} was not found"}), 404

def log_server_error(error, context=None):
    """
    Log a server-side error
    
    Args:
        error: Exception or error string
        context: Additional context information
    """
    try:
        if isinstance(error, Exception):
            error_type = error.__class__.__name__
            error_message = str(error)
            error_stack = traceback.format_exc()
        else:
            error_type = "ServerError"
            error_message = str(error)
            error_stack = "".join(traceback.format_stack())
        
        # Create error data
        error_data = {
            "type": error_type,
            "message": error_message,
            "stack": error_stack,
            "timestamp": datetime.datetime.now().isoformat(),
            "source": "server"
        }
        
        # Add context if provided
        if context:
            error_data["context"] = context
        
        # Add request info if available
        try:
            if request:
                error_data["request"] = {
                    "endpoint": request.path,
                    "method": request.method,
                    "ip": request.remote_addr,
                    "user_agent": request.headers.get("User-Agent", "Unknown")
                }
        except Exception:
            pass
        
        # Record the error
        record_error(error_data, source="server")
        
        # Update error summary
        update_error_summary(error_data)
        
        logger.error(f"Server error: {error_message}")
        
    except Exception as e:
        logger.error(f"Failed to log server error: {str(e)}")

def record_error(error_data, source="unknown"):
    """
    Record an error to the error log file
    
    Args:
        error_data: Error data dictionary
        source: Source of the error (client, server, etc.)
    """
    try:
        # Add timestamp if not present
        if "timestamp" not in error_data:
            error_data["timestamp"] = datetime.datetime.now().isoformat()
        
        # Add source if not present
        if "source" not in error_data:
            error_data["source"] = source
        
        # Load existing errors
        errors = []
        if os.path.exists(ERROR_LOG_FILE):
            try:
                with open(ERROR_LOG_FILE, 'r') as f:
                    errors = json.load(f)
            except json.JSONDecodeError:
                # If file is corrupted, start fresh
                errors = []
        
        # Add new error
        errors.append(error_data)
        
        # Limit the number of errors stored (keep the most recent 1000)
        max_errors = 1000
        if len(errors) > max_errors:
            errors = errors[-max_errors:]
        
        # Save to file
        with open(ERROR_LOG_FILE, 'w') as f:
            json.dump(errors, f, indent=2)
            
    except Exception as e:
        logger.error(f"Failed to record error: {str(e)}")

def load_errors():
    """
    Load errors from the error log file
    
    Returns:
        List of error dictionaries
    """
    if not os.path.exists(ERROR_LOG_FILE):
        return []
        
    try:
        with open(ERROR_LOG_FILE, 'r') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load errors: {str(e)}")
        return []

def update_error_summary(error_data):
    """
    Update error summary statistics
    
    Args:
        error_data: New error data to add to summary
    """
    try:
        # Load existing summary
        summary = {}
        if os.path.exists(ERROR_SUMMARY_FILE):
            try:
                with open(ERROR_SUMMARY_FILE, 'r') as f:
                    summary = json.load(f)
            except json.JSONDecodeError:
                # If file is corrupted, start fresh
                summary = {}
        
        # Initialize summary if needed
        if not summary:
            summary = {
                "total_errors": 0,
                "client_errors": 0,
                "server_errors": 0,
                "last_error": None,
                "error_types": {},
                "error_endpoints": {}
            }
        
        # Update counts
        summary["total_errors"] = summary.get("total_errors", 0) + 1
        
        source = error_data.get("source", "unknown")
        if source == "client":
            summary["client_errors"] = summary.get("client_errors", 0) + 1
        elif source == "server":
            summary["server_errors"] = summary.get("server_errors", 0) + 1
        
        # Update last error
        summary["last_error"] = {
            "timestamp": error_data.get("timestamp"),
            "type": error_data.get("type"),
            "message": error_data.get("message")
        }
        
        # Update error types
        error_type = error_data.get("type", "unknown")
        summary["error_types"][error_type] = summary.get("error_types", {}).get(error_type, 0) + 1
        
        # Update error endpoints
        endpoint = (error_data.get("request", {}).get("endpoint") or 
                   error_data.get("context", {}).get("route") or 
                   "unknown")
        summary["error_endpoints"][endpoint] = summary.get("error_endpoints", {}).get(endpoint, 0) + 1
        
        # Save to file
        with open(ERROR_SUMMARY_FILE, 'w') as f:
            json.dump(summary, f, indent=2)
            
    except Exception as e:
        logger.error(f"Failed to update error summary: {str(e)}")

def get_error_summary():
    """
    Get error summary statistics
    
    Returns:
        Error summary dictionary
    """
    if not os.path.exists(ERROR_SUMMARY_FILE):
        return {
            "total_errors": 0,
            "client_errors": 0,
            "server_errors": 0,
            "last_error": None,
            "error_types": {},
            "error_endpoints": {}
        }
        
    try:
        with open(ERROR_SUMMARY_FILE, 'r') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to get error summary: {str(e)}")
        return {
            "total_errors": 0,
            "client_errors": 0,
            "server_errors": 0,
            "last_error": None,
            "error_types": {},
            "error_endpoints": {}
        }