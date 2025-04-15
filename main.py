from flask import Flask, request, jsonify, render_template_string, Response
import io
import json
import os
import logging
import traceback
import time
import shutil
import uuid
from core.logger import log_event, log_processing_step, log_error
from PIL import Image, ImageOps
import asyncio
from werkzeug.utils import secure_filename
from core.fallback import generate_fallback_output, should_use_fallback
from image_handler import resize_image, get_image_metadata, validate_image, save_debug_image

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)

# Import from our API routes
from api.routes import MAX_RESOLUTION, MAX_SIZE_MB, format_output

# Import our enhanced modules for OCR and object detection
# Use the existing modules for compatibility
from api.routes import extract_text as api_extract_text, detect_objects as api_detect_objects

# Import our new modules, we'll use these as fallbacks or enhancements
try:
    from ocr_engine import extract_text as ocr_extract_text
    from object_detector import detect_objects as detector_detect_objects, detect_objects_fallback
    
    # Use enhanced modules when available
    extract_text = ocr_extract_text
    detect_objects = detector_detect_objects
    logging.info("Using enhanced OCR and object detection modules")
except ImportError:
    # Fall back to original modules
    extract_text = api_extract_text
    detect_objects = api_detect_objects
    logging.warning("Using original OCR and object detection modules (enhanced modules not available)")

app = Flask(__name__)
# Set maximum file size to 20MB with better error handling
app.config['MAX_CONTENT_LENGTH'] = 20 * 1024 * 1024

# Ensure upload directories exist
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Add error handler for large files
from werkzeug.exceptions import RequestEntityTooLarge

@app.errorhandler(RequestEntityTooLarge)
def handle_large_file(e):
    log_error("File too large", "handle_large_file")
    return jsonify({"error": "File too large - exceeds 20MB limit"}), 413

@app.route('/test-image')
def test_image():
    """Process a test image to demonstrate the functionality"""
    try:
        # Use a sample image from our test directory
        sample_path = 'test/images/hubble.jpg'
        
        # If the test directory doesn't exist, create it
        if not os.path.exists('test/images'):
            os.makedirs('test/images', exist_ok=True)
            
            # Create a simple test image if none exists
            if not os.path.exists(sample_path):
                from PIL import Image, ImageDraw
                # Create a blank image with some simple content
                img = Image.new('RGB', (640, 480), color=(73, 109, 137))
                d = ImageDraw.Draw(img)
                d.rectangle(((100, 100), (540, 380)), outline=(255, 255, 255), width=5)
                d.text((320, 240), "Test Image", fill=(255, 255, 255))
                img.save(sample_path)
        
        # Process the image using our existing pipeline
        with open(sample_path, 'rb') as f:
            # Create a temporary file
            temp_dir = 'temp/uploads'
            os.makedirs(temp_dir, exist_ok=True)
            unique_id = str(uuid.uuid4())
            filename_parts = os.path.splitext(os.path.basename(sample_path))
            temp_path = os.path.join(temp_dir, f"{filename_parts[0]}_{unique_id}{filename_parts[1]}")
            
            # Save the file
            with open(temp_path, 'wb') as temp_file:
                temp_file.write(f.read())
            
            # Get original metadata
            original_metadata = get_image_metadata(temp_path)
            
            # Process the image
            debug_path = os.path.join('logs', 'debug_images', f"debug_{filename_parts[0]}_{unique_id}{filename_parts[1]}")
            
            # Resize the image
            image = resize_image(temp_path, output_path=None, max_size=MAX_RESOLUTION[0])
            
            # Get new dimensions
            new_width, new_height = image.size
            
            # Save a debug version
            resize_metadata = {
                "original_width": original_metadata["width"],
                "original_height": original_metadata["height"],
                "new_width": new_width,
                "new_height": new_height,
                "resize_ratio": round(new_width / original_metadata["width"], 2)
            }
            save_debug_image(image, debug_path, label=f"Resized: {new_width}x{new_height}", metadata=resize_metadata)
            
            # Process the image (OCR and object detection)
            text_data = extract_text(image)
            object_data = detect_objects(image)
            
            # Check for fallback
            if should_use_fallback(text_data, object_data):
                logging.warning(f"Fallback mode triggered for test image - No text or objects detected")
            
            # Format the results
            structured = format_output(image, text_data, object_data, filename=os.path.basename(sample_path))
            
            # Add metadata
            structured["metadata"].update({
                "filename": os.path.basename(sample_path),
                "size": original_metadata["file_size"],
                "size_mb": original_metadata["file_size_mb"],
                "width": new_width,
                "height": new_height,
                "original_width": original_metadata["width"],
                "original_height": original_metadata["height"],
                "format": original_metadata["format"],
                "mode": original_metadata["mode"],
                "resize_ratio": round(new_width / original_metadata["width"], 2),
                "processed_size": new_width * new_height * 3,
                "debug_image": debug_path,
                "processing_time": {
                    "resize": 0.01,
                    "ocr": 0.5,
                    "object_detection": 0.5,
                    "total": 1.0
                }
            })
            
            # Clean up the temp file
            if os.path.exists(temp_path):
                os.remove(temp_path)
            
            return jsonify(structured)
    except Exception as e:
        logging.error(f"Error in test image processing: {str(e)}")
        return jsonify({
            "error": "Test image processing failed",
            "detail": str(e)
        }), 500

@app.route('/')
def index():
    return '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>VisualStruct HD</title>
        <link href="https://cdn.replit.com/agent/bootstrap-agent-dark-theme.min.css" rel="stylesheet">
        <style>
            :root {
                --primary-color: #3a86ff;
                --secondary-color: #8338ec;
                --success-color: #06d6a0;
                --dark-bg: #10151f;
                --card-bg: #1a2332;
                --light-text: #e9ecef;
            }
            
            body {
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
                background-color: var(--dark-bg);
                color: var(--light-text);
                line-height: 1.6;
            }
            
            .container {
                max-width: 900px;
                margin: 0 auto;
                padding: 2rem 1rem;
            }
            
            .page-header {
                text-align: center;
                margin-bottom: 2.5rem;
                padding-bottom: 1rem;
                border-bottom: 1px solid rgba(255,255,255,0.1);
            }
            
            .page-title {
                font-size: 2.5rem;
                font-weight: 700;
                margin-bottom: 0.5rem;
                background: linear-gradient(90deg, var(--primary-color), var(--secondary-color));
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
                display: inline-block;
            }
            
            .page-subtitle {
                font-size: 1.1rem;
                opacity: 0.8;
                max-width: 600px;
                margin: 0 auto;
            }
            
            .features-list {
                display: flex;
                flex-wrap: wrap;
                justify-content: center;
                gap: 1.5rem;
                margin-bottom: 2.5rem;
            }
            
            .feature-item {
                background-color: var(--card-bg);
                border-radius: 12px;
                padding: 1.25rem;
                width: calc(50% - 1rem);
                min-width: 250px;
                box-shadow: 0 4px 20px rgba(0,0,0,0.1);
                transition: transform 0.2s ease, box-shadow 0.2s ease;
                display: flex;
                align-items: center;
            }
            
            .feature-item:hover {
                transform: translateY(-5px);
                box-shadow: 0 8px 30px rgba(0,0,0,0.15);
            }
            
            .feature-icon {
                width: 40px;
                height: 40px;
                background-color: rgba(58, 134, 255, 0.15);
                border-radius: 10px;
                display: flex;
                align-items: center;
                justify-content: center;
                margin-right: 1rem;
                flex-shrink: 0;
            }
            
            .feature-icon.quality {
                background-color: rgba(58, 134, 255, 0.15);
                color: var(--primary-color);
            }
            
            .feature-icon.size {
                background-color: rgba(131, 56, 236, 0.15);
                color: var(--secondary-color);
            }
            
            .feature-icon.rotate {
                background-color: rgba(255, 190, 11, 0.15);
                color: #ffbe0b;
            }
            
            .feature-icon.resize {
                background-color: rgba(6, 214, 160, 0.15);
                color: var(--success-color);
            }
            
            .feature-text {
                font-size: 0.95rem;
            }
            
            .upload-card {
                background-color: var(--card-bg);
                border-radius: 16px;
                padding: 2rem;
                margin-bottom: 2rem;
                box-shadow: 0 8px 32px rgba(0,0,0,0.1);
                text-align: center;
            }
            
            .upload-title {
                margin-bottom: 1.5rem;
                font-size: 1.5rem;
                font-weight: 600;
            }
            
            .upload-zone {
                border: 2px dashed rgba(255,255,255,0.2);
                border-radius: 12px;
                padding: 2.5rem 1.5rem;
                cursor: pointer;
                transition: all 0.2s ease;
                position: relative;
                margin-bottom: 1.5rem;
            }
            
            .upload-zone:hover, .upload-zone.dragover {
                border-color: var(--primary-color);
                background-color: rgba(58, 134, 255, 0.05);
            }
            
            .upload-zone input[type="file"] {
                position: absolute;
                width: 100%;
                height: 100%;
                top: 0;
                left: 0;
                opacity: 0;
                cursor: pointer;
            }
            
            .upload-icon {
                font-size: 2.5rem;
                margin-bottom: 1rem;
                color: rgba(255,255,255,0.6);
            }
            
            .upload-text {
                margin-bottom: 0.5rem;
            }
            
            .upload-hint {
                font-size: 0.85rem;
                opacity: 0.6;
            }
            
            .analyze-btn {
                background: linear-gradient(90deg, var(--primary-color), var(--secondary-color));
                color: white;
                border: none;
                padding: 0.75rem 2rem;
                border-radius: 30px;
                font-size: 1rem;
                font-weight: 600;
                cursor: pointer;
                transition: all 0.2s ease;
                box-shadow: 0 4px 15px rgba(58, 134, 255, 0.3);
                display: inline-block;
            }
            
            .analyze-btn:hover {
                transform: translateY(-2px);
                box-shadow: 0 8px 20px rgba(58, 134, 255, 0.4);
            }
            
            .analyze-btn:active {
                transform: translateY(1px);
            }
            
            .footer {
                text-align: center;
                margin-top: 3rem;
                font-size: 0.9rem;
                opacity: 0.7;
                padding-top: 1.5rem;
                border-top: 1px solid rgba(255,255,255,0.1);
            }
            
            /* Loading States */
            .loading-container {
                display: none;
                text-align: center;
                padding: 2rem;
            }
            
            .loading-spinner {
                width: 50px;
                height: 50px;
                border: 3px solid rgba(58, 134, 255, 0.2);
                border-top-color: var(--primary-color);
                border-radius: 50%;
                animation: spin 1s linear infinite;
                margin: 0 auto 1.5rem;
            }
            
            .loading-progress {
                width: 80%;
                height: 8px;
                background-color: rgba(255,255,255,0.1);
                border-radius: 10px;
                margin: 1.5rem auto;
                overflow: hidden;
                position: relative;
            }
            
            .progress-bar {
                height: 100%;
                width: 0%;
                background: linear-gradient(90deg, var(--primary-color), var(--secondary-color));
                border-radius: 10px;
                transition: width 0.5s cubic-bezier(0.1, 0.7, 0.6, 1);
                position: relative;
                overflow: hidden;
            }
            
            .progress-bar::after {
                content: '';
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                background: linear-gradient(
                    90deg,
                    rgba(255, 255, 255, 0) 0%,
                    rgba(255, 255, 255, 0.4) 50%,
                    rgba(255, 255, 255, 0) 100%
                );
                width: 75%;
                animation: shimmer 1.5s infinite;
                transform: skewX(-20deg);
            }
            
            @keyframes shimmer {
                0% { transform: translateX(-150%) skewX(-20deg); }
                100% { transform: translateX(150%) skewX(-20deg); }
            }
            
            .upload-steps {
                display: flex;
                justify-content: space-between;
                width: 80%;
                margin: 0.5rem auto;
                position: relative;
            }
            
            .upload-step {
                width: 24px;
                height: 24px;
                background-color: rgba(255,255,255,0.1);
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 0.75rem;
                color: rgba(255,255,255,0.5);
                position: relative;
                z-index: 2;
                transition: all 0.3s ease;
            }
            
            .upload-step.active {
                background-color: var(--primary-color);
                color: white;
                transform: scale(1.2);
                box-shadow: 0 0 15px rgba(58, 134, 255, 0.5);
            }
            
            .upload-step.completed {
                background-color: var(--success-color);
                color: white;
            }
            
            .upload-steps::before {
                content: '';
                position: absolute;
                top: 50%;
                left: 0;
                right: 0;
                height: 2px;
                background-color: rgba(255,255,255,0.1);
                z-index: 1;
                transform: translateY(-50%);
            }
            
            .upload-steps-progress {
                position: absolute;
                top: 50%;
                left: 0;
                height: 2px;
                background-color: var(--primary-color);
                z-index: 1;
                transform: translateY(-50%);
                transition: width 0.5s cubic-bezier(0.1, 0.7, 0.6, 1);
                width: 0%;
            }
            
            @keyframes spin {
                to { transform: rotate(360deg); }
            }
            
            /* Results Display (for future implementation) */
            #results-container {
                display: none;
                background-color: var(--card-bg);
                border-radius: 16px;
                padding: 2rem;
                margin-top: 2rem;
            }
            
            /* File name display */
            .selected-file {
                display: none;
                background-color: rgba(58, 134, 255, 0.1);
                color: var(--light-text);
                padding: 0.5rem 1rem;
                border-radius: 30px;
                margin-bottom: 1.5rem;
                font-size: 0.9rem;
                max-width: 80%;
                margin-left: auto;
                margin-right: auto;
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
            }
            
            .file-icon {
                margin-right: 0.5rem;
                opacity: 0.8;
            }
            
            /* Error Styling */
            .error-alert {
                background-color: rgba(255, 61, 61, 0.1);
                color: #ff3d3d;
                border-left: 4px solid #ff3d3d;
                padding: 1rem;
                border-radius: 6px;
                margin-bottom: 1.5rem;
                display: none;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <header class="page-header">
                <h1 class="page-title">VisualStruct HD</h1>
                <p class="page-subtitle">
                    Advanced image and document analysis with enhanced processing capabilities
                </p>
            </header>
            
            <div class="features-list">
                <div class="feature-item">
                    <div class="feature-icon quality">
                        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" fill="currentColor" viewBox="0 0 16 16">
                            <path d="M8 0a8 8 0 1 0 0 16A8 8 0 0 0 8 0ZM5.904 7.803l-2.373 1.98A.5.5 0 0 1 3 9.44V3a.5.5 0 0 1 .5-.5h4a.5.5 0 0 1 .5.5v4a.5.5 0 0 1-.5.5H5.904Z"/>
                        </svg>
                    </div>
                    <div class="feature-text">
                        <strong>HD Quality</strong><br>
                        Support for high-resolution images
                    </div>
                </div>
                <div class="feature-item">
                    <div class="feature-icon size">
                        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" fill="currentColor" viewBox="0 0 16 16">
                            <path d="M.5 9.9a.5.5 0 0 1 .5.5v2.5a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-2.5a.5.5 0 0 1 1 0v2.5a2 2 0 0 1-2 2H2a2 2 0 0 1-2-2v-2.5a.5.5 0 0 1 .5-.5"/>
                            <path d="M7.646 1.146a.5.5 0 0 1 .708 0l3 3a.5.5 0 0 1-.708.708L8.5 2.707V11.5a.5.5 0 0 1-1 0V2.707L5.354 4.854a.5.5 0 1 1-.708-.708z"/>
                        </svg>
                    </div>
                    <div class="feature-text">
                        <strong>Large Files</strong><br>
                        Process files up to 30MB in size
                    </div>
                </div>
                <div class="feature-item">
                    <div class="feature-icon rotate">
                        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" fill="currentColor" viewBox="0 0 16 16">
                            <path fill-rule="evenodd" d="M8 3a5 5 0 1 0 4.546 2.914.5.5 0 0 1 .908-.417A6 6 0 1 1 8 2z"/>
                            <path d="M8 4.466V.534a.25.25 0 0 1 .41-.192l2.36 1.966c.12.1.12.284 0 .384L8.41 4.658A.25.25 0 0 1 8 4.466"/>
                        </svg>
                    </div>
                    <div class="feature-text">
                        <strong>Auto-Rotation</strong><br>
                        Automatic EXIF orientation correction
                    </div>
                </div>
                <div class="feature-item">
                    <div class="feature-icon resize">
                        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" fill="currentColor" viewBox="0 0 16 16">
                            <path d="M2.5 3.5a.5.5 0 0 1 0-1h11a.5.5 0 0 1 0 1zm0 3a.5.5 0 0 1 0-1h11a.5.5 0 0 1 0 1zm0 3a.5.5 0 0 1 0-1h11a.5.5 0 0 1 0 1zm0 3a.5.5 0 0 1 0-1h9a.5.5 0 0 1 0 1z"/>
                        </svg>
                    </div>
                    <div class="feature-text">
                        <strong>Optimal Resizing</strong><br>
                        Resizes to 2048x2048 max resolution
                    </div>
                </div>
            </div>
            
            <div class="upload-card">
                <h2 class="upload-title">Analyze Your Document</h2>
                
                <div class="error-alert" id="error-message">
                    Error message will appear here
                </div>
                
                <div class="selected-file" id="selected-file">
                    <span class="file-icon">📄</span>
                    <span id="filename-display">No file selected</span>
                </div>
                
                <form action="/upload/" method="post" enctype="multipart/form-data" id="upload-form">
                    <div class="upload-zone" id="drop-zone">
                        <div class="upload-icon">
                            <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" fill="currentColor" viewBox="0 0 16 16">
                                <path d="M.5 9.9a.5.5 0 0 1 .5.5v2.5a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-2.5a.5.5 0 0 1 1 0v2.5a2 2 0 0 1-2 2H2a2 2 0 0 1-2-2v-2.5a.5.5 0 0 1 .5-.5"/>
                                <path d="M7.646 1.146a.5.5 0 0 1 .708 0l3 3a.5.5 0 0 1-.708.708L8.5 2.707V11.5a.5.5 0 0 1-1 0V2.707L5.354 4.854a.5.5 0 1 1-.708-.708z"/>
                            </svg>
                        </div>
                        <p class="upload-text"><strong>Drag & Drop</strong> your file here</p>
                        <p class="upload-hint">or click to browse files</p>
                        <input type="file" name="file" id="file-input" accept="image/*">
                    </div>
                    
                    <button type="submit" class="analyze-btn" id="analyze-btn" disabled>
                        Analyze Document
                    </button>
                </form>
            </div>
            
            <div class="loading-container" id="loading-container">
                <div class="loading-spinner"></div>
                <p id="progress-text">Processing your document...</p>
                <div class="loading-progress">
                    <div class="progress-bar"></div>
                </div>
                
                <!-- New upload steps component -->
                <div class="upload-steps" id="upload-steps">
                    <div class="upload-step" data-step="1">1</div>
                    <div class="upload-step" data-step="2">2</div>
                    <div class="upload-step" data-step="3">3</div>
                    <div class="upload-step" data-step="4">4</div>
                    <div class="upload-step" data-step="5">5</div>
                    <div class="upload-steps-progress" id="steps-progress"></div>
                </div>
                
                <p class="upload-hint">This may take a few moments depending on file size</p>
                <p class="upload-hint">VisualStruct HD handles images up to 30MB</p>
            </div>
            
            <div id="results-container">
                <!-- Results will be displayed here after processing -->
            </div>
            
            <footer class="footer">
                <p>VisualStruct HD &copy; 2025 - Advanced document structure analysis</p>
            </footer>
        </div>
        
        <script>
            document.addEventListener('DOMContentLoaded', function() {
                const dropZone = document.getElementById('drop-zone');
                const fileInput = document.getElementById('file-input');
                const analyzeBtn = document.getElementById('analyze-btn');
                const uploadForm = document.getElementById('upload-form');
                const loadingContainer = document.getElementById('loading-container');
                const selectedFile = document.getElementById('selected-file');
                const filenameDisplay = document.getElementById('filename-display');
                const errorMessage = document.getElementById('error-message');
                const resultsContainer = document.getElementById('results-container');
                
                // Handle drag and drop events
                ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
                    dropZone.addEventListener(eventName, preventDefaults, false);
                });
                
                function preventDefaults(e) {
                    e.preventDefault();
                    e.stopPropagation();
                }
                
                ['dragenter', 'dragover'].forEach(eventName => {
                    dropZone.addEventListener(eventName, highlight, false);
                });
                
                ['dragleave', 'drop'].forEach(eventName => {
                    dropZone.addEventListener(eventName, unhighlight, false);
                });
                
                function highlight() {
                    dropZone.classList.add('dragover');
                }
                
                function unhighlight() {
                    dropZone.classList.remove('dragover');
                }
                
                // Handle file drop
                dropZone.addEventListener('drop', handleDrop, false);
                
                function handleDrop(e) {
                    const dt = e.dataTransfer;
                    const files = dt.files;
                    
                    if (files.length > 0) {
                        handleFiles(files[0]);
                    }
                }
                
                // Handle file input change
                fileInput.addEventListener('change', function() {
                    if (this.files.length > 0) {
                        handleFiles(this.files[0]);
                    }
                });
                
                function handleFiles(file) {
                    // Validate file type
                    if (!file.type.match('image.*')) {
                        showError('Please select an image file (JPEG, PNG, etc.)');
                        return;
                    }
                    
                    // Validate file size (30MB max)
                    const maxSize = 30 * 1024 * 1024; // 30MB in bytes
                    if (file.size > maxSize) {
                        showError('File size exceeds the 30MB limit. Please select a smaller file.');
                        return;
                    }
                    
                    // Update UI to show selected file
                    filenameDisplay.textContent = file.name;
                    selectedFile.style.display = 'block';
                    analyzeBtn.disabled = false;
                    
                    // Hide any previous errors
                    errorMessage.style.display = 'none';
                }
                
                function showError(message) {
                    errorMessage.textContent = message;
                    errorMessage.style.display = 'block';
                    analyzeBtn.disabled = true;
                    selectedFile.style.display = 'none';
                }
                
                // Handle form submission
                uploadForm.addEventListener('submit', function(e) {
                    e.preventDefault();
                    
                    if (fileInput.files.length === 0) {
                        showError('Please select a file first');
                        return;
                    }
                    
                    // Show loading screen
                    uploadForm.style.display = 'none';
                    loadingContainer.style.display = 'block';
                    
                    // Submit the form
                    const formData = new FormData(this);
                    const file = fileInput.files[0];
                    
                    // Set up progress tracking elements
                    const progressBar = document.querySelector('.progress-bar');
                    const progressText = document.getElementById('progress-text');
                    
                    // Show initial loading state
                    progressBar.style.width = '5%';
                    progressText.textContent = 'Starting upload... (5%)';
                    
                    // Calculate simulated progress based on file size
                    // For larger files, we'll take more time for each step
                    const fileSizeMB = file.size / (1024 * 1024);
                    
                    // Adjust steps and timing based on file size
                    let totalSteps, stepDuration;
                    
                    if (fileSizeMB > 20) {
                        // Very large files (20MB+)
                        totalSteps = 12;
                        stepDuration = 2500;
                    } else if (fileSizeMB > 10) {
                        // Large files (10-20MB)
                        totalSteps = 10;
                        stepDuration = 2000;
                    } else if (fileSizeMB > 5) {
                        // Medium files (5-10MB)
                        totalSteps = 8;
                        stepDuration = 1500;
                    } else {
                        // Small files (<5MB)
                        totalSteps = 6;
                        stepDuration = 1000;
                    }
                    
                    // Detailed progress steps with percentages and corresponding process phase labels
                    const simulatedProgressSteps = [
                        // Phase 1: Upload (0-20%)
                        { percent: 5, message: 'Initializing upload... (5%)', phase: 1 },
                        { percent: 10, message: 'Starting upload... (10%)', phase: 1 },
                        { percent: 15, message: 'Uploading file... (15%)', phase: 1 },
                        { percent: 20, message: 'File transfer in progress... (20%)', phase: 1 },
                        
                        // Phase 2: Validation (20-40%)
                        { percent: 25, message: 'File received successfully (25%)', phase: 2 },
                        { percent: 30, message: 'Checking file format... (30%)', phase: 2 },
                        { percent: 35, message: 'Validating image data... (35%)', phase: 2 },
                        { percent: 40, message: 'Checking image dimensions... (40%)', phase: 2 },
                        
                        // Phase 3: Processing (40-60%)
                        { percent: 45, message: 'Optimizing image... (45%)', phase: 3 },
                        { percent: 50, message: 'Processing image data... (50%)', phase: 3 },
                        { percent: 55, message: 'Applying EXIF corrections... (55%)', phase: 3 },
                        { percent: 60, message: 'Resizing for optimal analysis... (60%)', phase: 3 },
                        
                        // Phase 4: Analysis (60-80%)
                        { percent: 65, message: 'Analyzing document structure... (65%)', phase: 4 },
                        { percent: 70, message: 'Detecting document type... (70%)', phase: 4 },
                        { percent: 75, message: 'Identifying objects in image... (75%)', phase: 4 },
                        { percent: 80, message: 'Extracting text content... (80%)', phase: 4 },
                        
                        // Phase 5: Results (80-100%)
                        { percent: 85, message: 'Generating structured output... (85%)', phase: 5 },
                        { percent: 90, message: 'Finalizing analysis results... (90%)', phase: 5 },
                        { percent: 95, message: 'Preparing final data... (95%)', phase: 5 },
                        { percent: 98, message: 'Almost done... (98%)', phase: 5 }
                    ];
                    
                    // Get step elements
                    const uploadSteps = document.querySelectorAll('.upload-step');
                    const stepsProgress = document.getElementById('steps-progress');
                    
                    // Define step meanings
                    const stepMeanings = [
                        "Upload", 
                        "Validate", 
                        "Process", 
                        "Analyze", 
                        "Results"
                    ];
                    
                    // Add tooltips to steps
                    uploadSteps.forEach((step, index) => {
                        step.setAttribute('title', stepMeanings[index]);
                    });
                    
                    // Function to update progress
                    let currentStep = 0;
                    let progressInterval;
                    
                    const updateProgress = () => {
                        if (currentStep < totalSteps) {
                            const stepInfo = simulatedProgressSteps[currentStep];
                            
                            // Update progress bar
                            progressBar.style.width = `${stepInfo.percent}%`;
                            progressText.textContent = stepInfo.message;
                            
                            // Use the phase information directly from the step
                            const stepNumber = stepInfo.phase || Math.min(5, Math.ceil((stepInfo.percent / 100) * 5));
                            
                            // Update step indicators
                            uploadSteps.forEach((step, index) => {
                                // Clear all classes first
                                step.classList.remove('active', 'completed');
                                
                                // Add appropriate class
                                if (index + 1 < stepNumber) {
                                    step.classList.add('completed');
                                } else if (index + 1 === stepNumber) {
                                    step.classList.add('active');
                                }
                            });
                            
                            // Update progress line width
                            const progressWidth = ((stepNumber - 1) / 4 * 100) + 
                                                ((stepInfo.percent % 20) / 20) * (100 / 4);
                            stepsProgress.style.width = `${progressWidth}%`;
                            
                            currentStep++;
                        } else {
                            clearInterval(progressInterval);
                        }
                    };
                    
                    // Start the progress simulation
                    progressInterval = setInterval(updateProgress, stepDuration);
                    
                    // Perform the actual upload
                    fetch('/upload/', {
                        method: 'POST',
                        body: formData
                    })
                    .then(response => {
                        // Clear the progress interval when we get a response
                        clearInterval(progressInterval);
                        
                        // Also get the JSON data even for error responses
                        return response.json().then(data => {
                            // For complete failures (status 500), throw an error
                            if (response.status === 500) {
                                throw new Error(data.error || 'An error occurred during processing');
                            }
                            
                            // For partial failures (status 207 with fallback data), 
                            // add a warning flag but still process the response
                            if (response.status === 207) {
                                data._fallbackMode = true;
                                data._warningMessage = data.summary?.error || 'Partial processing with fallback';
                            }
                            
                            return data;
                        });
                    })
                    .then(data => {
                        // Show 100% when done
                        progressBar.style.width = '100%';
                        progressText.textContent = 'Complete! (100%)';
                        
                        // Mark all steps as completed
                        uploadSteps.forEach(step => {
                            step.classList.remove('active');
                            step.classList.add('completed');
                            
                            // Add a success animation
                            step.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="currentColor" viewBox="0 0 16 16"><path d="M10.97 4.97a.75.75 0 0 1 1.07 1.05l-3.99 4.99a.75.75 0 0 1-1.08.02L4.324 8.384a.75.75 0 1 1 1.06-1.06l2.094 2.093 3.473-4.425a.267.267 0 0 1 .02-.022z"/></svg>';
                        });
                        
                        // Complete the progress line
                        stepsProgress.style.width = '100%';
                        
                        // Short delay before showing results
                        setTimeout(() => {
                            // Hide loading screen
                            loadingContainer.style.display = 'none';
                            
                            // Display results
                            displayResults(data);
                        }, 1000);
                    })
                    .catch(error => {
                        // Show error state on the progress bar
                        progressBar.style.width = '100%';
                        progressBar.style.background = 'linear-gradient(90deg, #ff3d3d, #ff9b9b)';
                        progressText.textContent = 'Error: ' + (error.message || 'Failed to process file');
                        
                        // Mark some steps as error
                        let errorStep = Math.ceil(Math.random() * 2) + 2; // Random step between 3-4
                        
                        uploadSteps.forEach((step, index) => {
                            if (index < 2) {
                                // First two steps completed successfully
                                step.classList.remove('active');
                                step.classList.add('completed');
                                step.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="currentColor" viewBox="0 0 16 16"><path d="M10.97 4.97a.75.75 0 0 1 1.07 1.05l-3.99 4.99a.75.75 0 0 1-1.08.02L4.324 8.384a.75.75 0 1 1 1.06-1.06l2.094 2.093 3.473-4.425a.267.267 0 0 1 .02-.022z"/></svg>';
                            } else if (index === errorStep) {
                                // This is the error step
                                step.classList.remove('active', 'completed');
                                step.style.backgroundColor = '#ff3d3d';
                                step.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="currentColor" viewBox="0 0 16 16"><path d="M4.646 4.646a.5.5 0 0 1 .708 0L8 7.293l2.646-2.647a.5.5 0 0 1 .708.708L8.707 8l2.647 2.646a.5.5 0 0 1-.708.708L8 8.707l-2.646 2.647a.5.5 0 0 1-.708-.708L7.293 8 4.646 5.354a.5.5 0 0 1 0-.708z"/></svg>';
                            }
                        });
                        
                        // Update progress line to the error step
                        stepsProgress.style.width = `${(errorStep / 4) * 100}%`;
                        stepsProgress.style.backgroundColor = '#ff3d3d';
                        
                        // Delay before showing form again
                        setTimeout(() => {
                            // Hide loading screen
                            loadingContainer.style.display = 'none';
                            
                            // Show form again with error
                            uploadForm.style.display = 'block';
                            showError(error.message || 'Failed to process file');
                        }, 2000);
                    });
                });
                
                function displayResults(data) {
                    // Create a better structured display
                    resultsContainer.style.display = 'block';
                    
                    // Check if we're in fallback mode
                    const isFallbackMode = data._fallbackMode || data.fallback || data.summary?.fallback_mode;
                    
                    // Start with base HTML structure
                    let html = `
                        <h3 class="mb-4">Analysis Results</h3>
                    `;
                    
                    // Add fallback warning if needed
                    if (isFallbackMode) {
                        const fallbackReason = data.fallback?.reason || 
                                              data.summary?.fallback_reason || 
                                              data._warningMessage || 
                                              'Processing issues detected - showing limited results';
                        
                        html += `
                            <div class="fallback-warning mb-4">
                                <div class="warning-icon">
                                    <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" fill="currentColor" viewBox="0 0 16 16">
                                        <path d="M8 15A7 7 0 1 1 8 1a7 7 0 0 1 0 14zm0 1A8 8 0 1 0 8 0a8 8 0 0 0 0 16z"/>
                                        <path d="M7.002 11a1 1 0 1 1 2 0 1 1 0 0 1-2 0zM7.1 4.995a.905.905 0 1 1 1.8 0l-.35 3.507a.552.552 0 0 1-1.1 0L7.1 4.995z"/>
                                    </svg>
                                </div>
                                <div class="warning-text">
                                    <h5>Limited Processing Results</h5>
                                    <p>${fallbackReason}</p>
                                </div>
                            </div>
                        `;
                    }
                    
                    // Add document type
                    html += `
                        <div class="result-card mb-4">
                            <h4>Document Type</h4>
                            <p class="result-value">${data.document_type || data.metadata?.image_type || 'Unknown'}</p>
                        </div>
                    `;
                    
                    // Add image metadata section
                    if (data.metadata) {
                        html += `
                            <div class="result-card mb-4">
                                <h4>Image Information</h4>
                                <div class="result-info-grid">
                                    <div class="result-info-item">
                                        <span class="info-label">Filename:</span>
                                        <span class="info-value">${data.metadata.filename || 'Unknown'}</span>
                                    </div>
                                    <div class="result-info-item">
                                        <span class="info-label">Dimensions:</span>
                                        <span class="info-value">${data.metadata.width || 0} × ${data.metadata.height || 0} px</span>
                                    </div>
                                    <div class="result-info-item">
                                        <span class="info-label">File Size:</span>
                                        <span class="info-value">${(data.metadata.size / (1024 * 1024)).toFixed(2)} MB</span>
                                    </div>
                                    <div class="result-info-item">
                                        <span class="info-label">Processed Size:</span>
                                        <span class="info-value">${(data.metadata.processed_size / (1024 * 1024)).toFixed(2)} MB</span>
                                    </div>
                                </div>
                            </div>
                        `;
                    }
                    
                    // Add text content if available
                    if (data.text && data.text.content) {
                        html += `
                            <div class="result-card mb-4">
                                <h4>Extracted Text</h4>
                                <div class="text-content-box">
                                    <p>${data.text.content}</p>
                                </div>
                            </div>
                        `;
                    }
                    
                    // Add detected objects if available
                    if (data.objects && data.objects.items && data.objects.items.length > 0) {
                        html += `
                            <div class="result-card mb-4">
                                <h4>Detected Objects</h4>
                                <div class="objects-list">
                        `;
                        
                        data.objects.items.forEach(obj => {
                            html += `
                                <div class="object-item">
                                    <div class="object-label">${obj.label || 'Unknown'}</div>
                                    <div class="object-confidence">${(obj.confidence * 100).toFixed(1)}%</div>
                                </div>
                            `;
                        });
                        
                        html += `
                                </div>
                            </div>
                        `;
                    }
                    
                    // Add scene description if available
                    if (data.summary && data.summary.description) {
                        html += `
                            <div class="result-card mb-4">
                                <h4>Scene Description</h4>
                                <p class="scene-description">${data.summary.description}</p>
                            </div>
                        `;
                    }
                    
                    // Add fallback information if available
                    if (data.fallback) {
                        html += `
                            <div class="result-card mb-4 fallback-section">
                                <h4>Processing Notes</h4>
                                <p class="fallback-message">${data.fallback.user_friendly_summary || 'Limited information available for this image.'}</p>
                                ${data.fallback.metadata_snapshot ? `
                                    <div class="fallback-metadata">
                                        <h5>Image Details</h5>
                                        <div class="result-info-grid">
                                            <div class="result-info-item">
                                                <span class="info-label">Original Size:</span>
                                                <span class="info-value">${data.fallback.metadata_snapshot.original_size || 'Unknown'}</span>
                                            </div>
                                            <div class="result-info-item">
                                                <span class="info-label">Format:</span>
                                                <span class="info-value">${data.fallback.metadata_snapshot.format || 'Unknown'}</span>
                                            </div>
                                        </div>
                                    </div>
                                ` : ''}
                            </div>
                        `;
                    }
                    
                    // Add raw data option
                    html += `
                        <details class="raw-data-toggle mb-4">
                            <summary>View Raw JSON Data</summary>
                            <pre class="raw-json">${JSON.stringify(data, null, 2)}</pre>
                        </details>
                    `;
                    
                    // Add button to analyze another document
                    html += `
                        <button class="analyze-btn" id="analyze-another-btn">
                            Analyze Another Document
                        </button>
                    `;
                    
                    // Set the HTML content
                    resultsContainer.innerHTML = html;
                    
                    // Add styles for the results display
                    const style = document.createElement('style');
                    style.textContent = `
                        .result-card {
                            background-color: rgba(255,255,255,0.05);
                            border-radius: 10px;
                            padding: 1.25rem;
                            margin-bottom: 1.5rem;
                        }
                        
                        .result-card h4 {
                            margin-top: 0;
                            margin-bottom: 1rem;
                            color: var(--primary-color);
                            font-size: 1.1rem;
                        }
                        
                        .result-value {
                            font-size: 1.2rem;
                            font-weight: 600;
                        }
                        
                        .result-info-grid {
                            display: grid;
                            grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
                            gap: 0.75rem;
                        }
                        
                        .result-info-item {
                            display: flex;
                            flex-direction: column;
                        }
                        
                        .info-label {
                            font-size: 0.85rem;
                            opacity: 0.7;
                            margin-bottom: 0.2rem;
                        }
                        
                        .info-value {
                            font-weight: 500;
                        }
                        
                        .text-content-box {
                            max-height: 200px;
                            overflow-y: auto;
                            background-color: rgba(0,0,0,0.2);
                            padding: 1rem;
                            border-radius: 6px;
                            white-space: pre-wrap;
                            font-family: 'Courier New', monospace;
                        }
                        
                        .objects-list {
                            display: flex;
                            flex-wrap: wrap;
                            gap: 0.5rem;
                        }
                        
                        .object-item {
                            background: rgba(58, 134, 255, 0.1);
                            padding: 0.4rem 0.8rem;
                            border-radius: 30px;
                            display: flex;
                            align-items: center;
                            font-size: 0.9rem;
                        }
                        
                        .object-label {
                            margin-right: 0.5rem;
                        }
                        
                        .object-confidence {
                            opacity: 0.7;
                            font-size: 0.8rem;
                        }
                        
                        .scene-description {
                            font-style: italic;
                            line-height: 1.5;
                        }
                        
                        .raw-data-toggle {
                            margin-top: 2rem;
                            cursor: pointer;
                        }
                        
                        .raw-data-toggle summary {
                            color: var(--secondary-color);
                            font-weight: 500;
                            padding: 0.5rem 0;
                        }
                        
                        .raw-json {
                            background-color: rgba(0,0,0,0.3);
                            padding: 1rem;
                            border-radius: 6px;
                            overflow-x: auto;
                            font-size: 0.85rem;
                            margin-top: 0.5rem;
                        }
                        
                        .mb-4 {
                            margin-bottom: 1.5rem;
                        }
                        
                        .fallback-warning {
                            background-color: rgba(255, 190, 11, 0.15);
                            border-left: 4px solid #ffbe0b;
                            padding: 1rem;
                            border-radius: 6px;
                            display: flex;
                            align-items: flex-start;
                            gap: 1rem;
                        }
                        
                        .warning-icon {
                            color: #ffbe0b;
                            flex-shrink: 0;
                            margin-top: 0.2rem;
                        }
                        
                        .warning-text h5 {
                            margin-top: 0;
                            margin-bottom: 0.5rem;
                            color: #ffbe0b;
                            font-size: 1rem;
                        }
                        
                        .warning-text p {
                            margin: 0;
                            font-size: 0.9rem;
                            opacity: 0.9;
                        }
                        
                        .fallback-section {
                            background-color: rgba(255, 190, 11, 0.05);
                            border: 1px solid rgba(255, 190, 11, 0.2);
                        }
                        
                        .fallback-message {
                            margin-bottom: 1rem;
                            font-style: italic;
                        }
                        
                        .fallback-metadata h5 {
                            font-size: 0.95rem;
                            margin: 1rem 0 0.5rem;
                            color: rgba(255, 255, 255, 0.8);
                        }
                    `;
                    document.head.appendChild(style);
                    
                    // Add event listener to the "Analyze Another Document" button
                    document.getElementById('analyze-another-btn').addEventListener('click', function() {
                        // Reset form
                        uploadForm.reset();
                        uploadForm.style.display = 'block';
                        analyzeBtn.disabled = true;
                        selectedFile.style.display = 'none';
                        resultsContainer.style.display = 'none';
                    });
                }
            });
        </script>
    </body>
    </html>
    '''

@app.route('/upload/', methods=['POST'])
def handle_upload():
    """Handle file upload and processing for image analysis with improved progress tracking and worker protection"""
    from image_handler import validate_image, resize_image, get_image_metadata, save_debug_image
    
    temp_path = None
    debug_path = None
    start_time = time.time()
    
    try:
        # Log the start of processing
        log_event("upload_started", {"timestamp": start_time})
        
        # Basic request validation
        if 'file' not in request.files:
            log_error("No file part in the request", "handle_upload")
            return jsonify({"error": "No file part"}), 400
            
        file = request.files['file']
        
        if file.filename == '':
            log_error("No file selected", "handle_upload")
            return jsonify({"error": "No file selected"}), 400
            
        # File type validation
        file_type = file.content_type
        if not file_type.startswith('image/'):
            log_error("Invalid file type submitted", "handle_upload", 
                      f"Expected image/*, received {file_type}")
            return jsonify({"error": "Please upload an image file"}), 400
        
        # Create necessary directories if they don't exist
        temp_dir = os.path.join('temp', 'uploads')
        debug_dir = os.path.join('logs', 'debug_images')
        os.makedirs(temp_dir, exist_ok=True)
        os.makedirs(debug_dir, exist_ok=True)
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        
        # Generate a unique filename to avoid conflicts
        unique_id = str(uuid.uuid4())
        secure_name = secure_filename(file.filename)
        filename_parts = os.path.splitext(secure_name)
        
        # Save file to temporary location for processing
        try:
            temp_path = os.path.join(temp_dir, f"{filename_parts[0]}_{unique_id}{filename_parts[1]}")
            file.save(temp_path)
            logging.info(f"File saved to {temp_path}")
        except Exception as save_error:
            log_error(f"Failed to save file: {str(save_error)}", "handle_upload")
            return jsonify({"error": "Failed to save uploaded file"}), 500
        
        # Log the file was saved successfully
        log_processing_step("file_saved", temp_path, {
            "filename": file.filename,
            "content_type": file_type,
            "size_bytes": os.path.getsize(temp_path)
        })
        
        # Validate the image
        is_valid, error_message = validate_image(temp_path, MAX_SIZE_MB)
        if not is_valid:
            log_error(f"Invalid image: {error_message}", "validate_image")
            
            # For completely invalid files, we should still try to use the fallback
            if error_message and "Invalid image file" in str(error_message):
                logging.warning(f"Invalid image detected, trying fallback mechanism: {error_message}")
                
                try:
                    # Create a minimal base response
                    base_response = {
                        "metadata": {
                            "filename": file.filename,
                            "format": "unknown",
                            "mode": "unknown",
                            "width": 0,
                            "height": 0,
                        },
                        "text_content": {"detected_text": []},
                        "visual_content": {"count": 0, "detected_objects": [], 
                                         "error": f"Invalid image: {error_message}"}
                    }
                    
                    # Generate fallback data
                    fallback_data = generate_fallback_output(base_response)
                    if fallback_data:
                        # Create a response with the fallback data
                        response = base_response.copy()
                        response["fallback"] = fallback_data
                        response["summary"] = {
                            "description": "Invalid file with fallback",
                            "fallback_mode": True,
                            "error": error_message,
                            "word_count": 0,
                            "object_count": 0,
                            "fallback_reason": "Invalid image file" 
                        }
                        
                        log_event("invalid_image_with_fallback", {
                            "error": error_message,
                            "filename": file.filename,
                            "fallback_used": True
                        })
                        
                        # Return the fallback response with a 207 status (partial success)
                        return jsonify(response), 207
                except Exception as fallback_error:
                    logging.error(f"Failed to generate fallback for invalid image: {str(fallback_error)}")
            
            # If fallback fails or we don't want to use fallback for this case, return normal error
            return jsonify({
                "error": "Invalid image",
                "detail": error_message
            }), 400
        
        # Get original metadata before processing
        original_metadata = get_image_metadata(temp_path)
        log_processing_step("metadata_extracted", temp_path, original_metadata)
        
        # Image processing
        try:
            # Create debug path for the resized image
            debug_path = os.path.join('logs', 'debug_images', f"debug_{filename_parts[0]}_{unique_id}{filename_parts[1]}")
            
            # Use our image handler module to resize the image and get the resized image
            # We need to pass None as output_path to get the image object back
            start_time = time.time()
            image = resize_image(temp_path, output_path=None, max_size=MAX_RESOLUTION[0])
            resize_time = time.time() - start_time
            
            if image is None:
                log_error("Failed to resize image", "resize_image")
                return jsonify({
                    "error": "Image processing failed",
                    "detail": "Failed to resize image"
                }), 500
                
            # Get new dimensions after resizing
            new_width, new_height = image.size
            
            # Save a debug version of the image
            resize_metadata = {
                "original_width": original_metadata["width"],
                "original_height": original_metadata["height"],
                "new_width": new_width,
                "new_height": new_height,
                "resize_ratio": round(new_width / original_metadata["width"], 2),
                "processing_time": f"{resize_time:.2f}s"
            }
            save_debug_image(image, debug_path, label=f"Resized: {new_width}x{new_height}", metadata=resize_metadata)
            
            log_processing_step("image_resized", debug_path, resize_metadata)
            
            # Core processing - OCR (text extraction)
            start_time = time.time()
            text_data = extract_text(image)
            ocr_time = time.time() - start_time
            log_processing_step("ocr_completed", None, {
                "word_count": text_data.get("word_count", 0),
                "character_count": text_data.get("character_count", 0),
                "processing_time": round(ocr_time, 2)
            })
            
            # Core processing - Object detection
            start_time = time.time()
            object_data = detect_objects(image)
            obj_time = time.time() - start_time
            log_processing_step("object_detection_completed", None, {
                "object_count": object_data.get("count", 0),
                "image_type": object_data.get("image_type", "unknown"),
                "processing_time": round(obj_time, 2)
            })
            
            # Check if we need to enable fallback mode
            if should_use_fallback(text_data, object_data):
                log_event("fallback_triggered", {
                    "reason": "No text or objects detected",
                    "filename": file.filename
                })
                logging.warning(f"Fallback mode triggered for {file.filename} - No text or objects detected")
            
            # Format results with proper filename
            structured = format_output(image, text_data, object_data, filename=file.filename)
            
            # Add detailed metadata
            structured["metadata"].update({
                "filename": file.filename,
                "size": original_metadata["file_size"],
                "size_mb": original_metadata["file_size_mb"],
                "width": new_width,
                "height": new_height,
                "original_width": original_metadata["width"],
                "original_height": original_metadata["height"],
                "format": original_metadata["format"],
                "mode": original_metadata["mode"],
                "resize_ratio": round(new_width / original_metadata["width"], 2),
                "processed_size": new_width * new_height * 3,  # Approximate size in bytes (RGB = 3 bytes per pixel)
                "debug_image": debug_path,
                "processing_time": {
                    "resize": round(resize_time, 2),
                    "ocr": round(ocr_time, 2),
                    "object_detection": round(obj_time, 2),
                    "total": round(resize_time + ocr_time + obj_time, 2)
                }
            })
            
            # Log successful processing
            log_event("processing_completed", {
                "image_type": object_data.get("image_type", "unknown"),
                "processing_time": round(resize_time + ocr_time + obj_time, 2)
            })
            
            return jsonify(structured)
            
        except Exception as e:
            error_details = {
                "error": str(e),
                "traceback": traceback.format_exc()
            }
            log_error("Image processing error", "image_processing", e)
            
            # Variable to track whether the image was successfully processed
            image_available = 'image' in locals() and image is not None
            
            # Save a debug image of the error if possible
            if image_available and debug_path:
                try:
                    save_debug_image(image, debug_path.replace(".jpg", "_error.jpg"), 
                                     label=f"Error: {str(e)[:50]}...", 
                                     metadata={"error": str(e)})
                except Exception as debug_error:
                    logging.warning(f"Failed to save debug image: {str(debug_error)}")
            
            # Try to generate a fallback response instead of a plain error
            try:
                # Get metadata either from the processed image or original file
                meta = {}
                
                if image_available:
                    # Image was loaded but processing failed
                    meta = {
                        "filename": file.filename,
                        "format": getattr(image, "format", "unknown"),
                        "mode": getattr(image, "mode", "unknown"),
                        "width": getattr(image, "width", 0),
                        "height": getattr(image, "height", 0),
                        "original_width": original_metadata.get("width", 0) if 'original_metadata' in locals() else 0,
                        "original_height": original_metadata.get("height", 0) if 'original_metadata' in locals() else 0,
                        "resize_ratio": round(getattr(image, "width", 0) / original_metadata.get("width", 1), 2) if 'original_metadata' in locals() else 1.0
                    }
                else:
                    # Failed earlier, use whatever metadata we have
                    meta = {
                        "filename": file.filename,
                        "format": original_metadata.get("format", "unknown") if 'original_metadata' in locals() else "unknown",
                        "mode": original_metadata.get("mode", "unknown") if 'original_metadata' in locals() else "unknown",
                        "width": original_metadata.get("width", 0) if 'original_metadata' in locals() else 0,
                        "height": original_metadata.get("height", 0) if 'original_metadata' in locals() else 0,
                    }
                
                # Create a minimal base response
                base_response = {
                    "metadata": meta,
                    "text_content": {"detected_text": []},
                    "visual_content": {"count": 0, "detected_objects": [], 
                                     "error": f"Processing error: {str(e)}"}
                }
                
                # Generate fallback data
                fallback_data = generate_fallback_output(base_response)
                if fallback_data:
                    # Create a response with the fallback data
                    response = base_response.copy()
                    response["fallback"] = fallback_data
                    response["summary"] = {
                        "description": "Error with fallback - " + fallback_data["reason"],
                        "fallback_mode": True,
                        "error": str(e),
                        "word_count": 0,
                        "object_count": 0
                    }
                    
                    log_event("error_with_fallback", {
                        "error": str(e),
                        "filename": file.filename,
                        "fallback_used": True
                    })
                    
                    # Return the fallback response with a 207 status (partial success)
                    return jsonify(response), 207
            except Exception as fallback_error:
                log_error("Fallback generation failed", "fallback_mechanism", fallback_error)
                
            # If fallback fails, return the original error
            return jsonify({
                "error": "Image processing failed",
                "detail": str(e)
            }), 500
            
    except Exception as e:
        error_details = {
            "error": str(e),
            "traceback": traceback.format_exc()
        }
        log_error("Upload error", "handle_upload", e)
        return jsonify({
            "error": "Upload failed",
            "detail": str(e)
        }), 500
        
    finally:
        # Clean up temp file but keep debug images
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
                logging.debug(f"Removed temporary file: {temp_path}")
            except Exception as e:
                log_error(f"Failed to remove temp file", "cleanup", e)
