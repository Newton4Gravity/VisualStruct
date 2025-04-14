"""
Error logging module for VisualStruct

This module provides functionality to log errors from the client and server sides.
"""

import json
import os
import logging
import datetime
from flask import request, jsonify

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("VisualStruct")

# Ensure logs directory exists
LOGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(LOGS_DIR, exist_ok=True)

ERROR_LOG_FILE = os.path.join(LOGS_DIR, "error_log.json")
ERROR_SUMMARY_FILE = os.path.join(LOGS_DIR, "error_summary.json")

def setup_error_logging_routes(app):
    """
    Set up error logging routes for Flask app
    
    Args:
        app: Flask application
    """
    @app.route('/log-error', methods=['POST'])
    def log_client_error():
        """
        Endpoint to log client-side errors
        
        Returns:
            JSON response
        """
        try:
            error_data = request.json
            
            # Check if it's a batch of errors
            if error_data.get('type') == 'batch' and 'errors' in error_data:
                for error in error_data['errors']:
                    record_error(error, source='client_batch')
                return jsonify({"status": "success", "message": f"Logged {len(error_data['errors'])} errors"})
            
            # Single error
            record_error(error_data, source='client')
            return jsonify({"status": "success", "message": "Error logged successfully"})
            
        except Exception as e:
            logger.exception("Error while logging client error")
            return jsonify({"status": "error", "message": str(e)}), 500
    
    @app.route('/admin/errors', methods=['GET'])
    def view_errors():
        """
        View error logs in the browser (admin only)
        
        Returns:
            HTML page with error logs
        """
        # This should be protected with authentication in production
        try:
            errors = load_errors()
            summary = get_error_summary()
            
            html = f"""
            <!DOCTYPE html>
            <html lang="en">
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>VisualStruct Error Logs</title>
                <link href="https://cdn.replit.com/agent/bootstrap-agent-dark-theme.min.css" rel="stylesheet">
                <style>
                    .error-item {{
                        margin-bottom: 20px;
                        padding: 15px;
                        border-radius: 5px;
                        background-color: var(--bs-dark);
                        border-left: 5px solid var(--bs-danger);
                    }}
                    .error-header {{
                        display: flex;
                        justify-content: space-between;
                        margin-bottom: 10px;
                    }}
                    .error-timestamp {{
                        color: var(--bs-gray);
                        font-size: 0.85rem;
                    }}
                    .error-type {{
                        color: var(--bs-danger);
                        font-weight: bold;
                    }}
                    .error-message {{
                        font-weight: bold;
                        margin-bottom: 10px;
                    }}
                    .error-details {{
                        background-color: rgba(0,0,0,0.2);
                        padding: 10px;
                        border-radius: 5px;
                        overflow-x: auto;
                    }}
                    .summary-card {{
                        background-color: var(--bs-dark);
                        border-radius: 5px;
                        padding: 15px;
                        margin-bottom: 20px;
                    }}
                    .summary-title {{
                        font-size: 1.1rem;
                        margin-bottom: 10px;
                        color: var(--bs-info);
                    }}
                </style>
            </head>
            <body class="bg-dark text-light">
                <div class="container py-4">
                    <h1 class="mb-4">
                        <svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" fill="currentColor" class="bi bi-bug-fill me-2" viewBox="0 0 16 16">
                            <path d="M4.978.855a.5.5 0 1 0-.956.29l.41 1.352A4.985 4.985 0 0 0 3 6h10a4.985 4.985 0 0 0-1.432-3.503l.41-1.352a.5.5 0 1 0-.956-.29l-.291.956A4.978 4.978 0 0 0 8 1a4.979 4.979 0 0 0-2.731.811l-.29-.956z"/>
                            <path d="M13 6v1H8.5v8.975A5 5 0 0 0 13 11h.5a.5.5 0 0 1 .5.5v.5a.5.5 0 1 0 1 0v-.5a1.5 1.5 0 0 0-1.5-1.5H13V9h1.5a.5.5 0 0 0 0-1H13V7h.5A1.5 1.5 0 0 0 15 5.5V5a.5.5 0 0 0-1 0v.5a.5.5 0 0 1-.5.5H13zm-5.5 9.975V7H3V6h-.5a.5.5 0 0 1-.5-.5V5a.5.5 0 0 0-1 0v.5A1.5 1.5 0 0 0 2.5 7H3v1H1.5a.5.5 0 0 0 0 1H3v1h-.5A1.5 1.5 0 0 0 1 11.5v.5a.5.5 0 1 0 1 0v-.5a.5.5 0 0 1 .5-.5H3a5 5 0 0 0 4.5 4.975z"/>
                        </svg>
                        VisualStruct Error Logs
                    </h1>
                    
                    <div class="row mb-4">
                        <div class="col-md-6">
                            <div class="summary-card">
                                <div class="summary-title">Error Summary</div>
                                <p><strong>Total Errors:</strong> {summary.get('total_errors', 0)}</p>
                                <p><strong>Errors Today:</strong> {summary.get('errors_today', 0)}</p>
                                <p><strong>Most Common Error:</strong> {summary.get('most_common_error', 'None')}</p>
                                <p><strong>Last Error:</strong> {summary.get('last_error_time', 'Never')}</p>
                            </div>
                        </div>
                        <div class="col-md-6">
                            <div class="summary-card">
                                <div class="summary-title">Error Types</div>
                                <ul>
            """
            
            # Add error types
            for error_type, count in summary.get('error_types', {}).items():
                html += f"<li><strong>{error_type}:</strong> {count}</li>"
            
            html += """
                                </ul>
                            </div>
                        </div>
                    </div>
                    
                    <div class="d-flex justify-content-between align-items-center mb-4">
                        <h2>Recent Errors</h2>
                        <div>
                            <button class="btn btn-sm btn-outline-danger" id="clear-logs">Clear Logs</button>
                            <button class="btn btn-sm btn-outline-light" id="refresh-logs">Refresh</button>
                        </div>
                    </div>
                    
                    <div class="error-list">
            """
            
            # Add errors
            for error in errors[-50:]:  # Show the most recent 50 errors
                timestamp = error.get('timestamp', '')
                error_type = error.get('type', 'unknown')
                message = error.get('message', 'No message')
                details = error.get('stack', json.dumps(error, indent=2))
                
                html += f"""
                    <div class="error-item">
                        <div class="error-header">
                            <div class="error-type">{error_type}</div>
                            <div class="error-timestamp">{timestamp}</div>
                        </div>
                        <div class="error-message">{message}</div>
                        <div class="error-details">
                            <pre>{details}</pre>
                        </div>
                    </div>
                """
            
            html += """
                    </div>
                </div>
                
                <script>
                    // Clear logs
                    document.getElementById('clear-logs').addEventListener('click', function() {
                        if (confirm('Are you sure you want to clear all error logs?')) {
                            fetch('/admin/errors/clear', { method: 'POST' })
                                .then(response => response.json())
                                .then(data => {
                                    if (data.status === 'success') {
                                        window.location.reload();
                                    } else {
                                        alert('Failed to clear logs: ' + data.message);
                                    }
                                })
                                .catch(err => {
                                    alert('Error: ' + err.message);
                                });
                        }
                    });
                    
                    // Refresh logs
                    document.getElementById('refresh-logs').addEventListener('click', function() {
                        window.location.reload();
                    });
                </script>
            </body>
            </html>
            """
            
            return html
        except Exception as e:
            logger.exception("Error while viewing error logs")
            return f"<h1>Error</h1><p>{str(e)}</p>"
    
    @app.route('/admin/errors/clear', methods=['POST'])
    def clear_error_logs():
        """
        Clear error logs (admin only)
        
        Returns:
            JSON response
        """
        # This should be protected with authentication in production
        try:
            if os.path.exists(ERROR_LOG_FILE):
                os.remove(ERROR_LOG_FILE)
            
            if os.path.exists(ERROR_SUMMARY_FILE):
                os.remove(ERROR_SUMMARY_FILE)
                
            return jsonify({"status": "success", "message": "Error logs cleared successfully"})
        except Exception as e:
            logger.exception("Error while clearing error logs")
            return jsonify({"status": "error", "message": str(e)}), 500

def log_server_error(error, context=None):
    """
    Log a server-side error
    
    Args:
        error: Exception or error string
        context: Additional context information
    """
    if isinstance(error, Exception):
        error_data = {
            "type": "server_error",
            "message": str(error),
            "stack": getattr(error, "__traceback__", None),
            "context": context
        }
    else:
        error_data = {
            "type": "server_error",
            "message": str(error),
            "context": context
        }
    
    record_error(error_data, source="server")

def record_error(error_data, source="unknown"):
    """
    Record an error to the error log file
    
    Args:
        error_data: Error data dictionary
        source: Source of the error (client, server, etc.)
    """
    try:
        # Ensure timestamp exists
        if "timestamp" not in error_data:
            error_data["timestamp"] = datetime.datetime.utcnow().isoformat()
        
        # Add source
        error_data["source"] = source
        
        # Load existing errors
        errors = load_errors()
        
        # Add new error
        errors.append(error_data)
        
        # Save errors
        with open(ERROR_LOG_FILE, "w") as f:
            json.dump(errors, f, indent=2)
        
        # Update summary
        update_error_summary(error_data)
        
        # Log to console
        error_type = error_data.get("type", "unknown")
        error_msg = error_data.get("message", "No message")
        logger.error(f"Error [{error_type}]: {error_msg} (source: {source})")
        
    except Exception as e:
        logger.exception(f"Failed to record error: {e}")

def load_errors():
    """
    Load errors from the error log file
    
    Returns:
        List of error dictionaries
    """
    if not os.path.exists(ERROR_LOG_FILE):
        return []
    
    try:
        with open(ERROR_LOG_FILE, "r") as f:
            return json.load(f)
    except Exception as e:
        logger.exception(f"Failed to load errors: {e}")
        return []

def update_error_summary(error_data):
    """
    Update error summary statistics
    
    Args:
        error_data: New error data to add to summary
    """
    try:
        summary = get_error_summary()
        
        # Update total errors
        summary["total_errors"] = summary.get("total_errors", 0) + 1
        
        # Check if error is from today
        today = datetime.datetime.utcnow().date().isoformat()
        error_date = datetime.datetime.fromisoformat(
            error_data.get("timestamp", datetime.datetime.utcnow().isoformat())
        ).date().isoformat()
        
        if error_date == today:
            summary["errors_today"] = summary.get("errors_today", 0) + 1
        
        # Update last error time
        summary["last_error_time"] = error_data.get("timestamp", datetime.datetime.utcnow().isoformat())
        
        # Update error types
        error_type = error_data.get("type", "unknown")
        error_types = summary.get("error_types", {})
        error_types[error_type] = error_types.get(error_type, 0) + 1
        summary["error_types"] = error_types
        
        # Update most common error
        most_common_error = None
        max_count = 0
        for error_type, count in error_types.items():
            if count > max_count:
                most_common_error = error_type
                max_count = count
        
        summary["most_common_error"] = most_common_error
        
        # Save summary
        with open(ERROR_SUMMARY_FILE, "w") as f:
            json.dump(summary, f, indent=2)
            
    except Exception as e:
        logger.exception(f"Failed to update error summary: {e}")

def get_error_summary():
    """
    Get error summary statistics
    
    Returns:
        Error summary dictionary
    """
    if not os.path.exists(ERROR_SUMMARY_FILE):
        return {
            "total_errors": 0,
            "errors_today": 0,
            "most_common_error": None,
            "last_error_time": None,
            "error_types": {}
        }
    
    try:
        with open(ERROR_SUMMARY_FILE, "r") as f:
            summary = json.load(f)
        
        # Reset today's errors if it's a new day
        today = datetime.datetime.utcnow().date().isoformat()
        if "last_summary_date" in summary and summary["last_summary_date"] != today:
            summary["errors_today"] = 0
        
        summary["last_summary_date"] = today
        
        return summary
    except Exception as e:
        logger.exception(f"Failed to get error summary: {e}")
        return {
            "total_errors": 0,
            "errors_today": 0,
            "most_common_error": None,
            "last_error_time": None,
            "error_types": {}
        }