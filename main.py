from flask import Flask, request, jsonify, render_template_string, send_from_directory
import os
import uuid
import time
import logging
import json
from PIL import Image
from werkzeug.utils import secure_filename
from error_logger import log_error, log_js_error, get_recent_errors

# Set up logging
app_logger = logging.getLogger("app")
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# Import API functions for handling image processing
from api.routes import extract_text, detect_objects, format_output

app = Flask(__name__)
logger = logging.getLogger("main")

# Route to serve the main page
@app.route('/')
def index():
    html_content = '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>VisualStruct HD</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                margin: 0;
                padding: 20px;
                background-color: #f5f5f5;
            }
            .container {
                max-width: 800px;
                margin: 0 auto;
                background-color: white;
                padding: 20px;
                border-radius: 8px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }
            h1 {
                color: #333;
                text-align: center;
            }
            .upload-zone {
                border: 2px dashed #ccc;
                padding: 20px;
                text-align: center;
                margin: 20px 0;
                cursor: pointer;
            }
            .button {
                background-color: #4CAF50;
                color: white;
                padding: 10px 15px;
                border: none;
                border-radius: 4px;
                cursor: pointer;
                font-size: 16px;
            }
            .button:disabled {
                background-color: #cccccc;
                cursor: not-allowed;
            }
            .hidden {
                display: none;
            }
            .results {
                margin-top: 20px;
                padding: 15px;
                background-color: #f9f9f9;
                border-radius: 4px;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>VisualStruct HD</h1>
            <p>Upload an image to analyze its structure and content.</p>
            
            <div id="uploadZone" class="upload-zone">
                <p>Drag and drop an image here or click to select</p>
                <input type="file" id="fileInput" accept="image/*" style="display: none;">
            </div>
            
            <div id="selectedFile" style="display: none;">
                <p>Selected file: <span id="fileName"></span></p>
            </div>
            
            <button id="analyzeBtn" class="button" disabled>Analyze Image</button>
            
            <div id="results" class="results hidden">
                <!-- Results will be displayed here -->
            </div>
        </div>
        
        <script>
            // DOM Elements
            const fileInput = document.getElementById('fileInput');
            const uploadZone = document.getElementById('uploadZone');
            const analyzeBtn = document.getElementById('analyzeBtn');
            const selectedFile = document.getElementById('selectedFile');
            const fileName = document.getElementById('fileName');
            const results = document.getElementById('results');
            
            // Variable to store the selected file
            let currentFile = null;
            
            // Event listeners
            uploadZone.addEventListener('click', () => fileInput.click());
            fileInput.addEventListener('change', handleFileSelect);
            uploadZone.addEventListener('dragover', handleDragOver);
            uploadZone.addEventListener('dragleave', handleDragLeave);
            uploadZone.addEventListener('drop', handleDrop);
            analyzeBtn.addEventListener('click', uploadAndAnalyze);
            
            // Function to handle file selection
            function handleFileSelect(e) {
                const file = e.target.files[0];
                if (file) {
                    validateAndSetFile(file);
                }
            }
            
            // Function to handle drag over
            function handleDragOver(e) {
                e.preventDefault();
                e.stopPropagation();
                uploadZone.style.border = '2px dashed #4CAF50';
            }
            
            // Function to handle drag leave
            function handleDragLeave(e) {
                e.preventDefault();
                e.stopPropagation();
                uploadZone.style.border = '2px dashed #ccc';
            }
            
            // Function to handle drop
            function handleDrop(e) {
                e.preventDefault();
                e.stopPropagation();
                uploadZone.style.border = '2px dashed #ccc';
                
                if (e.dataTransfer.files.length) {
                    const file = e.dataTransfer.files[0];
                    validateAndSetFile(file);
                }
            }
            
            // Function to validate and set file
            function validateAndSetFile(file) {
                // Check if file is an image
                if (!file.type.startsWith('image/')) {
                    alert('Please select an image file.');
                    return;
                }
                
                // Check file size (max 30MB)
                const maxSize = 30 * 1024 * 1024; // 30MB in bytes
                if (file.size > maxSize) {
                    alert(`File size exceeds 30MB limit. Your file is ${(file.size / (1024 * 1024)).toFixed(2)}MB.`);
                    return;
                }
                
                // Set current file and update UI
                currentFile = file;
                fileName.textContent = file.name;
                selectedFile.style.display = 'block';
                analyzeBtn.disabled = false;
            }
            
            // Function to upload and analyze
            function uploadAndAnalyze() {
                if (!currentFile) {
                    alert('Please select a file first.');
                    return;
                }
                
                // Create FormData and append file
                const formData = new FormData();
                formData.append('file', currentFile);
                
                // Set UI for uploading
                analyzeBtn.disabled = true;
                analyzeBtn.textContent = 'Processing...';
                
                // Send request to server
                fetch('/upload/', {
                    method: 'POST',
                    body: formData
                })
                .then(response => {
                    if (!response.ok) {
                        return response.json().then(data => {
                            throw new Error(data.error || data.detail || 'Upload failed');
                        });
                    }
                    return response.json();
                })
                .then(data => {
                    // Display results
                    displayResults(data);
                })
                .catch(error => {
                    alert('Error: ' + error.message);
                })
                .finally(() => {
                    analyzeBtn.textContent = 'Analyze Image';
                    analyzeBtn.disabled = false;
                });
            }
            
            // Function to display results
            function displayResults(data) {
                // Clear previous results
                results.innerHTML = '';
                
                // Create header
                const header = document.createElement('h2');
                header.textContent = 'Analysis Results';
                results.appendChild(header);
                
                // Display image type
                const imageType = document.createElement('p');
                imageType.innerHTML = `<strong>Image Type:</strong> ${data.metadata.image_type || 'Unknown'}`;
                results.appendChild(imageType);
                
                // Display text content if available
                if (data.text && data.text.content) {
                    const textHeader = document.createElement('h3');
                    textHeader.textContent = 'Extracted Text';
                    results.appendChild(textHeader);
                    
                    const textContent = document.createElement('div');
                    textContent.innerHTML = data.text.content.split('\\n').map(line => `<p>${line}</p>`).join('');
                    results.appendChild(textContent);
                }
                
                // Display objects if available
                if (data.objects && data.objects.items && data.objects.items.length > 0) {
                    const objectsHeader = document.createElement('h3');
                    objectsHeader.textContent = 'Detected Objects';
                    results.appendChild(objectsHeader);
                    
                    const objectsList = document.createElement('ul');
                    data.objects.items.forEach(item => {
                        const li = document.createElement('li');
                        li.textContent = `${item.label} (${Math.round(item.confidence * 100)}% confidence)`;
                        objectsList.appendChild(li);
                    });
                    results.appendChild(objectsList);
                }
                
                // Show results section
                results.classList.remove('hidden');
            }
        </script>
    </body>
    </html>
    '''
    return render_template_string(html_content)

# Define routes for error logging
@app.route('/log/js-error', methods=['POST'])
def log_javascript_error():
    """Handle JavaScript error logging from the frontend"""
    try:
        error_data = request.json
        if not error_data:
            return jsonify({"status": "error", "message": "No error data provided"}), 400
            
        message = error_data.get('message', 'Unknown JS error')
        url = error_data.get('url')
        line = error_data.get('line')
        stack = error_data.get('stack')
        
        # Log the error
        log_js_error(message, url, line, stack)
        
        return jsonify({"status": "success", "message": "Error logged"}), 200
    except Exception as e:
        app_logger.error(f"Failed to log JS error: {str(e)}")
        return jsonify({"status": "error", "message": "Error processing log"}), 500

@app.route('/logs/errors/recent', methods=['GET'])
def get_error_logs():
    """Get recent error logs for debugging"""
    error_type = request.args.get('type')
    limit = request.args.get('limit', 10, type=int)
    
    errors = get_recent_errors(error_type, limit)
    return jsonify({"errors": errors})

# Define constants for file handling
MAX_RESOLUTION = (2048, 2048)
MAX_SIZE_MB = 30

# Create uploads folder if it doesn't exist
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route('/upload/', methods=['POST']) 
def handle_upload():
    """Handle file upload and processing for image analysis"""
    temp_path = None
    resized_path = None
    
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
        if not file_type or not file_type.startswith('image/'):
            logger.warning(f"Invalid file type: {file_type}")
            return jsonify({"error": "Please upload an image file"}), 400
            
        # Save the uploaded file
        from image_handler import resize_image, get_image_metadata, is_supported_format
        from prompt_generator import generate_dalle_prompt
        
        # Creating unique filename
        unique_filename = f"upload_{int(time.time())}_{uuid.uuid4().hex}{os.path.splitext(file.filename)[1]}"
        temp_path = os.path.join(UPLOAD_FOLDER, unique_filename)
        file.save(temp_path)
        
        # Size validation
        file_size = os.path.getsize(temp_path)
        file_size_mb = file_size / (1024 * 1024)
        
        if file_size_mb > MAX_SIZE_MB:
            return jsonify({
                "error": f"File exceeds max size of {MAX_SIZE_MB}MB",
                "detail": f"Your file is {file_size_mb:.2f}MB"
            }), 413
            
        # Check if format is supported
        if not is_supported_format(temp_path):
            return jsonify({
                "error": "Unsupported image format",
                "detail": "Please upload a PNG, JPG, JPEG, or WEBP image"
            }), 400
            
        # Create resized version for processing
        resized_path = os.path.join(UPLOAD_FOLDER, f"resized_{unique_filename}")
        resize_image(temp_path, resized_path, max_size=MAX_RESOLUTION[0])
        
        # Get metadata from resized image
        try:
            metadata = get_image_metadata(resized_path)
            original_metadata = get_image_metadata(temp_path)
        except Exception as e:
            logger.error(f"Metadata extraction error: {str(e)}")
            return jsonify({
                "error": "Invalid image format",
                "detail": "Could not process the image metadata"
            }), 400
            
        # Core processing with error handling
        try:
            # Open image for processing
            image = Image.open(resized_path)
            if image.mode != 'RGB':
                image = image.convert("RGB")
                
            # Extract text using OCR
            text_data = extract_text(image)
            
            # Detect objects
            object_data = detect_objects(image)
            
            # Format results
            structured = format_output(image, text_data, object_data)
            
            # Generate a prompt based on the analysis
            try:
                image_type = structured["metadata"]["image_type"]
                prompt = generate_dalle_prompt(
                    metadata, 
                    structured["summary"], 
                    structured["text"]["blocks"] if "blocks" in structured["text"] else [], 
                    context=image_type
                )
                structured["prompt"] = prompt
            except Exception as e:
                logger.error(f"Prompt generation error: {str(e)}")
                structured["prompt"] = "Could not generate a prompt from this image."
            
            # Add metadata
            structured["metadata"].update({
                "filename": file.filename,
                "size": file_size,
                "width": metadata["width"],
                "height": metadata["height"],
                "original_width": original_metadata["width"],
                "original_height": original_metadata["height"],
                "original_size": file_size,
                "format": metadata["format"],
                "mode": metadata["mode"]
            })
            
            logger.info(f"Successfully processed image: {file.filename}")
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
        # Clean up temp files
        for path in [temp_path, resized_path]:
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except Exception as e:
                    logger.warning(f"Failed to remove temp file {path}: {str(e)}")