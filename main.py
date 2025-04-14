from flask import Flask, request, jsonify, render_template, Response
import io
import json
from PIL import Image, ImageOps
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

@app.route('/')
def index():
    return '''
    <html>
        <head>
            <title>VisualStruct HD</title>
            <style>
                body {
                    font-family: Arial, sans-serif;
                    max-width: 800px;
                    margin: 0 auto;
                    padding: 20px;
                }
                h1 {
                    color: #333;
                }
                .upload-form {
                    margin: 20px 0;
                    padding: 20px;
                    border: 1px solid #ddd;
                    border-radius: 5px;
                }
                .info {
                    background-color: #f8f8f8;
                    padding: 15px;
                    border-left: 4px solid #2196F3;
                    margin-bottom: 20px;
                }
                .button {
                    background-color: #4CAF50;
                    border: none;
                    color: white;
                    padding: 10px 20px;
                    text-align: center;
                    text-decoration: none;
                    display: inline-block;
                    font-size: 16px;
                    margin: 10px 2px;
                    cursor: pointer;
                    border-radius: 4px;
                }
            </style>
        </head>
        <body>
            <h1>VisualStruct HD</h1>
            <div class="info">
                <p>This is the HD version of VisualStruct that supports high-quality images up to 30MB.</p>
                <p>It automatically resizes images to 2048x2048 max resolution and fixes EXIF rotation.</p>
            </div>
            
            <div class="upload-form">
                <h2>Upload Image</h2>
                <form action="/upload/" method="post" enctype="multipart/form-data">
                    <input type="file" name="file" accept="image/*">
                    <button type="submit" class="button">Analyze Image</button>
                </form>
            </div>
        </body>
    </html>
    '''

@app.route('/upload/', methods=['POST'])
def handle_upload():
    try:
        if 'file' not in request.files:
            return jsonify({"error": "No file part"}), 400
            
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
            
        # Read file into memory
        image_bytes = file.read()
        
        # Check file size
        if len(image_bytes) > MAX_SIZE_MB * 1024 * 1024:
            return jsonify({
                "error": f"File exceeds max size of {MAX_SIZE_MB}MB",
                "detail": f"Your file is {len(image_bytes) / (1024*1024):.2f}MB"
            }), 413
        
        # Process the image
        try:
            # Open image
            image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            
            # Auto-rotate based on EXIF data
            image = ImageOps.exif_transpose(image)
            
            # Resize to max resolution while maintaining aspect ratio
            image.thumbnail(MAX_RESOLUTION)
            
            # Run image processing
            try:
                text_data = extract_text(image)
            except Exception as text_error:
                print(f"Text extraction error: {str(text_error)}")
                # Provide fallback text data structure
                text_data = {"detected_text": [], "text_summary": ""}
                
            try:
                object_data = detect_objects(image)
            except Exception as object_error:
                print(f"Object detection error: {str(object_error)}")
                # Provide fallback object data structure
                object_data = {"detected_objects": [], "count": 0, "image_type": "scene"}
            
            # Format the results
            try:
                structured = format_output(image, text_data, object_data)
            except Exception as format_error:
                print(f"Formatting error: {str(format_error)}")
                # Create basic structure if formatting fails
                structured = {
                    "metadata": {
                        "width": image.width,
                        "height": image.height,
                        "format": getattr(image, "format", "JPEG")
                    },
                    "summary": {
                        "description": "Processed image",
                        "is_text_heavy": bool(text_data.get("detected_text")),
                        "is_visual_heavy": bool(object_data.get("count", 0) > 0)
                    },
                    "text_content": text_data,
                    "visual_content": object_data
                }
            
            # Add image metadata
            if isinstance(structured.get("metadata"), dict):
                structured["metadata"].update({
                    "filename": file.filename,
                    "size": len(image_bytes),
                    "original_size": len(image_bytes),
                    "processed_size": image.width * image.height * 3  # Approximate size after processing
                })
            else:
                # If metadata is not a dict, create one
                structured["metadata"] = {
                    "filename": file.filename,
                    "size": len(image_bytes),
                    "width": image.width,
                    "height": image.height,
                    "format": getattr(image, "format", "JPEG")
                }
            
            return jsonify(structured)
            
        except Exception as e:
            print(f"Image processing error: {str(e)}")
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
