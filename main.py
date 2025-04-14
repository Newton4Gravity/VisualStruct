import flask
from flask import Flask, render_template, request, jsonify
import json
import os
from datetime import datetime

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Initialize log file if it doesn't exist
if not os.path.exists("logs/setup_log.json"):
    with open("logs/setup_log.json", "w") as file:
        json.dump({"log": [], "status": "initialized"}, file, indent=2)

def log_event(event: str):
    """
    Log an event to the setup_log.json file
    
    Args:
        event (str): The event to log
    """
    try:
        with open("logs/setup_log.json", "r+") as file:
            data = json.load(file)
            data["log"].append({
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "event": event
            })
            file.seek(0)
            json.dump(data, file, indent=2)
            file.truncate()
    except Exception as e:
        print(f"Error logging event: {e}")

# Create Flask app
app = Flask(__name__, template_folder="templates")

# Define setup_routes function to avoid the import error
def setup_routes(app):
    # Import the actual setup_routes function
    from api.routes import setup_routes as api_setup_routes
    # Call the imported function
    api_setup_routes(app)

# Setup routes
setup_routes(app)

# Log app initialization
log_event("App initialized")

# Update status to running
try:
    with open("logs/setup_log.json", "r+") as file:
        data = json.load(file)
        data["status"] = "running"
        file.seek(0)
        json.dump(data, file, indent=2)
        file.truncate()
except Exception as e:
    print(f"Error updating status: {e}")

if __name__ == "__main__":
    log_event("Server started")
    app.run(host="0.0.0.0", port=5000, debug=True)
