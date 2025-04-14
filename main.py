from flask import Flask, request, jsonify, render_template, Response
import io
import json
from PIL import Image, ImageOps, UnidentifiedImageError
import os
import traceback
from datetime import datetime
import tempfile

# Import the HD processor module
from core.hd_processor import process_image_hd, MAX_SIZE_MB, MAX_RESOLUTION
from core.ocr import perform_ocr
from core.vision import detect_objects
from core.formatter import format_response
from core.classifier import classify_image
from core.screenshot_detector import is_likely_screenshot

app = Flask(__name__)

# Import the DALL-E Prompt Generator app
import dalle_prompt_api
# Register the Blueprint with a URL prefix
app.register_blueprint(dalle_prompt_api.app, url_prefix='/dalle')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload/', methods=['POST'])
def handle_upload():
    try:
        # Check if file exists in request
        if 'file' not in request.files:
            return jsonify({"error": "No file part", "detail": "No file was included in the request"}), 400
            
        file = request.files['file']
        
        # Check if file is empty
        if file.filename == '':
            return jsonify({"error": "No file selected", "detail": "The file has no name"}), 400
            
        # Check if file is an image
        content_type = file.content_type
        if not content_type.startswith("image/"):
            return jsonify({
                "error": "Only image files are allowed", 
                "detail": f"Received content type: {content_type}"
            }), 400
        
        # Create a temporary file
        with tempfile.NamedTemporaryFile(delete=False) as temp_file:
            # Read the file bytes
            image_bytes = file.read()
            temp_file_path = temp_file.name
            temp_file.write(image_bytes)
        
        try:
            # Use the HD processor to handle the image
            try:
                # Process the image with HD features
                image, hd_metadata = process_image_hd(image_bytes, file.filename)
                
                # Check if this is a screenshot
                is_screenshot, device_source = is_likely_screenshot(file.filename, image)
                
                # Classify image type
                classification = classify_image(temp_file_path)
                image_type = classification.get("image_type", "unknown")
                
                # Check for classification error
                if "error" in classification:
                    print(f"Classification warning: {classification['error']}")
                    image_type = "unknown"
                
                # Perform OCR
                text_results = perform_ocr(temp_file_path, is_screenshot)
                
                # Detect objects
                object_results = detect_objects(temp_file_path, image_type)
                
                # Format the response
                image_metadata = {
                    "filename": file.filename,
                    "format": getattr(image, "format", "JPEG"),
                    "width": image.width,
                    "height": image.height,
                    "size": len(image_bytes),
                    "is_screenshot": is_screenshot,
                    "device_source": device_source if is_screenshot else None,
                    "type": image_type,
                    "confidence": classification.get("confidence", 0.5),
                    "hd_processed": True,
                    "max_dimension": max(image.width, image.height)
                }
                
                # Combine with HD metadata
                image_metadata.update(hd_metadata)
                
                # Create the final structured response
                structured_data = format_response(image_metadata, text_results, object_results)
                
                # Clean up temporary file
                os.unlink(temp_file_path)
                
                return jsonify(structured_data)
                
            except UnidentifiedImageError:
                return jsonify({
                    "error": "Invalid image format",
                    "detail": "The file could not be identified as a valid image format"
                }), 400
                
            except Exception as e:
                print(f"Processing error: {str(e)}")
                print(traceback.format_exc())
                return jsonify({
                    "error": "Failed to process image",
                    "detail": str(e)
                }), 500
        
        except Exception as e:
            # Make sure to clean up temporary file in case of error
            try:
                os.unlink(temp_file_path)
            except:
                pass
                
            return jsonify({
                "error": "Image processing failed",
                "detail": str(e)
            }), 500
            
    except Exception as e:
        print(f"Upload error: {str(e)}")
        return jsonify({
            "error": "Upload failed",
            "detail": str(e)
        }), 500
