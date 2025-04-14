from flask import Flask, request, jsonify, render_template, Response
import io
import json
import os
import time
from PIL import Image, ImageOps
import tempfile
from werkzeug.utils import secure_filename
import logging
import uuid

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('main')

# Import API functions for handling image processing
from api.routes import format_output, extract_text, detect_objects

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

# Define constants for file handling
MAX_RESOLUTION = (2048, 2048)
MAX_SIZE_MB = 30

@app.route('/upload/', methods=['POST']) 
def handle_upload():
    """Handle file upload and processing for image analysis"""
    temp_path = None
    try:
        logger.info("Starting file upload processing in main.py")
        
        # Basic request validation
        if 'file' not in request.files:
            logger.warning("No file part in request")
            return jsonify({"error": "No file part"}), 400
            
        file = request.files['file']
        
        if file.filename == '':
            logger.warning("Empty filename submitted")
            return jsonify({"error": "No file selected"}), 400
            
        # File type validation
        file_type = file.content_type
        if not file_type.startswith('image/'):
            logger.warning(f"Invalid file type: {file_type}")
            return jsonify({"error": "Please upload an image file"}), 400
        
        # Create a safe temporary file using tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as tmp_file:
            temp_path = tmp_file.name
            file.save(temp_path)
            
            # Size validation
            file_size = os.path.getsize(temp_path)
            file_size_mb = file_size / (1024 * 1024)
            
            if file_size_mb > MAX_SIZE_MB:
                return jsonify({
                    "error": f"File exceeds max size of {MAX_SIZE_MB}MB",
                    "detail": f"Your file is {file_size_mb:.2f}MB"
                }), 413
            
            # Image processing
            try:
                # Open and preprocess image with error handling
                try:
                    image = Image.open(temp_path)
                    if image.mode != 'RGB':
                        image = image.convert("RGB")
                except Exception as e:
                    logger.error(f"Image opening error: {str(e)}")
                    return jsonify({
                        "error": "Invalid image format",
                        "detail": "The file could not be identified as a valid image"
                    }), 400
                
                # Store original dimensions
                original_width, original_height = image.size
                
                # Auto-rotate based on EXIF data
                try:
                    image = ImageOps.exif_transpose(image)
                except Exception as e:
                    logger.warning(f"EXIF processing error: {str(e)}")
                    # Continue even if EXIF processing fails
                
                # Resize to max resolution while maintaining aspect ratio
                image.thumbnail(MAX_RESOLUTION)
                new_width, new_height = image.size
                
                # Core processing with error handling
                try:
                    text_data = extract_text(image)
                except Exception as e:
                    logger.error(f"Text extraction error: {str(e)}")
                    text_data = {"error": str(e), "content": ""}
                
                try:
                    object_data = detect_objects(image)
                except Exception as e:
                    logger.error(f"Object detection error: {str(e)}")
                    object_data = {"error": str(e), "items": []}
                
                # Format results
                try:
                    structured = format_output(image, text_data, object_data)
                except Exception as e:
                    logger.error(f"Result formatting error: {str(e)}")
                    structured = {
                        "metadata": {"image_type": "unknown"},
                        "summary": {"description": "Processing error occurred"},
                        "text": text_data,
                        "objects": object_data
                    }
                
                # Add metadata
                structured["metadata"].update({
                    "filename": file.filename,
                    "size": file_size,
                    "width": new_width,
                    "height": new_height,
                    "original_width": original_width,
                    "original_height": original_height,
                    "original_size": file_size,
                    "processed_size": new_width * new_height * 3  # Approximate size after processing
                })
                
                return jsonify(structured)
                
            except Exception as e:
                logger.error(f"Image processing error: {str(e)}")
                return jsonify({
                    "error": "Image processing failed",
                    "detail": str(e)
                }), 500
                
    except Exception as e:
        logger.error(f"Upload error: {str(e)}")
        return jsonify({
            "error": "Upload failed",
            "detail": str(e)
        }), 500
        
    finally:
        # Clean up temp file
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception as e:
                logger.warning(f"Failed to remove temp file {temp_path}: {str(e)}")