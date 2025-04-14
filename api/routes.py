from flask import render_template, request, jsonify, make_response
import os
import json
import traceback
from datetime import datetime
import tempfile
from core.ocr import perform_ocr
from core.vision import detect_objects
from core.formatter import format_response
from core.classifier import classify_image
from core.screenshot_detector import is_likely_screenshot
import shutil
from PIL import Image, UnidentifiedImageError
import io
import werkzeug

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

def setup_routes(app):
    """Set up routes for the Flask application"""
    
    @app.route('/')
    def get_index():
        """
        Render the index page
        
        Returns:
            str: The rendered HTML
        """
        return render_template("index.html")
    
    @app.errorhandler(Exception)
    def handle_error(e):
        """
        Global error handler for all routes
        
        Returns:
            jsonify: Error details
        """
        error_message = str(e)
        stack_trace = traceback.format_exc()
        log_event(f"Error: {error_message}\nStack trace: {stack_trace}")
        
        # Return JSON error response
        return jsonify({
            "error": "Processing failed",
            "detail": error_message,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }), 500

    @app.route('/upload/', methods=['POST'])
    def upload_file():
        """
        Process an uploaded image file
        
        Returns:
            jsonify: The processed image data
        """
        try:
            # Check if file exists in request
            if 'file' not in request.files:
                log_event("No file part in the request")
                return jsonify({"error": "No file part", "detail": "No file was included in the request"}), 400
                
            file = request.files['file']
            
            # Check if file is empty
            if file.filename == '':
                log_event("No file selected for uploading")
                return jsonify({"error": "No file selected", "detail": "The file has no name"}), 400
                
            # Check if file is an image
            content_type = file.content_type
            if not content_type.startswith("image/"):
                log_event(f"Invalid file type uploaded: {content_type}")
                return jsonify({
                    "error": "Only image files are allowed", 
                    "detail": f"Received content type: {content_type}"
                }), 400
            
            # Create a temporary file
            with tempfile.NamedTemporaryFile(delete=False) as temp_file:
                file.save(temp_file.name)
                temp_file_path = temp_file.name
            
            try:
                # Open the image to validate it
                try:
                    image = Image.open(temp_file_path)
                    width, height = image.size
                    format_type = image.format
                except UnidentifiedImageError:
                    log_event("Invalid image format uploaded")
                    return jsonify({
                        "error": "Invalid image format",
                        "detail": "The file could not be identified as a valid image format"
                    }), 400
                except Exception as img_error:
                    log_event(f"Error opening image: {str(img_error)}")
                    return jsonify({
                        "error": "Failed to process image",
                        "detail": str(img_error)
                    }), 400
                
                # File size check
                file_size = os.path.getsize(temp_file_path)
                if file_size > 5 * 1024 * 1024:  # 5MB limit
                    log_event(f"Image too large: {file_size / (1024*1024):.2f}MB")
                    return jsonify({
                        "error": "Image too large",
                        "detail": f"The file size is {file_size / (1024*1024):.2f}MB. Please upload an image smaller than 5MB."
                    }), 400
                
                # Check if the image is a screenshot
                is_screenshot, source_device = is_likely_screenshot(file.filename, image)
                if is_screenshot:
                    log_event(f"Detected screenshot from {source_device} device")
                
                # Get image metadata
                image_metadata = {
                    "filename": file.filename,
                    "content_type": content_type,
                    "size": os.path.getsize(temp_file_path),
                    "width": width,
                    "height": height,
                    "format": format_type,
                    "is_screenshot": is_screenshot,
                    "screenshot_source": source_device if is_screenshot else None
                }
                
                # Classify the image type first
                log_event("Starting image classification")
                classification = classify_image(temp_file_path)
                image_type = classification.get("image_type", "document")
                log_event(f"Image classified as: {image_type}")
                
                # Apply different processing based on image type
                if image_type == "document":
                    # For documents, perform OCR
                    log_event("Starting OCR processing for document")
                    text_results = perform_ocr(temp_file_path, is_screenshot)
                    log_event("OCR processing completed")
                else:
                    # For portraits and scenes, skip OCR
                    log_event(f"Skipping OCR for {image_type}")
                    text_results = {
                        "detected_text": [],
                        "text_summary": ""
                    }
                
                # Detect objects in the image, passing the image type
                log_event(f"Starting object detection for {image_type}")
                object_results = detect_objects(temp_file_path, image_type)
                log_event("Object detection completed")
                
                # Format the response
                response_data = format_response(image_metadata, text_results, object_results)
                
                # Add image classification details to the response
                response_data["classification"] = {
                    "image_type": image_type,
                    "confidence": classification.get("confidence", 0.0),
                    "features": classification.get("features", {}),
                    "is_screenshot": is_screenshot,
                    "screenshot_source": source_device if is_screenshot else None
                }
                
                # Include warning if this is a screenshot of the app itself
                if is_screenshot and text_results.get("is_filtered", False):
                    response_data["warnings"]["is_app_screenshot"] = True
                    response_data["warnings"]["screenshot_note"] = (
                        "This appears to be a screenshot of the VisualStruct app itself. "
                        "Some UI text has been filtered from the results."
                    )
                
                log_event(f"Image uploaded and processed successfully as {image_type}")
                return jsonify(response_data)
            finally:
                # Clean up the temporary file
                if os.path.exists(temp_file_path):
                    os.unlink(temp_file_path)
                
        except Exception as e:
            log_event(f"Error processing upload: {str(e)}")
            # Return a more detailed error response
            error_detail = str(e)
            return jsonify({
                "error": "Processing failed",
                "detail": error_detail,
                "timestamp": datetime.utcnow().isoformat() + "Z"
            }), 500
