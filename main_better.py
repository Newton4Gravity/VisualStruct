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
        <link href="https://cdn.replit.com/agent/bootstrap-agent-dark-theme.min.css" rel="stylesheet">
        <style>
            :root {
                --primary-color: #4a6cf7;
                --secondary-color: #ff8700;
                --success-color: #28a745;
                --error-color: #dc3545;
            }
            
            /* Header styles */
            .app-header {
                background-color: var(--bs-dark);
                color: white;
                padding: 2rem 0;
                margin-bottom: 2rem;
            }
            
            /* Upload zone */
            .upload-zone {
                border: 3px dashed var(--bs-border-color);
                border-radius: 8px;
                padding: 2rem;
                text-align: center;
                cursor: pointer;
                transition: border-color 0.3s, background-color 0.3s;
                margin-bottom: 1.5rem;
            }
            
            .upload-zone.dragover {
                border-color: var(--primary-color);
                background-color: rgba(74, 108, 247, 0.05);
            }
            
            .upload-icon {
                font-size: 3rem;
                color: var(--bs-secondary);
                margin-bottom: 1rem;
            }
            
            /* Processing steps */
            .steps-container {
                display: flex;
                justify-content: space-between;
                margin: 2rem 0;
                position: relative;
            }
            
            .steps-progress-bar {
                position: absolute;
                height: 3px;
                background-color: var(--success-color);
                top: 30px;
                left: 0;
                width: 0%;
                transition: width 0.6s ease;
                z-index: 1;
            }
            
            .step {
                width: 60px;
                text-align: center;
                position: relative;
                z-index: 2;
                background-color: var(--bs-body-bg);
                padding: 0 10px;
            }
            
            .step-icon {
                width: 60px;
                height: 60px;
                border-radius: 50%;
                background-color: var(--bs-body-bg);
                border: 2px solid var(--bs-border-color);
                display: flex;
                justify-content: center;
                align-items: center;
                margin: 0 auto 10px;
                color: var(--bs-secondary);
                font-size: 24px;
                transition: all 0.3s;
            }
            
            .step.active .step-icon {
                background-color: var(--primary-color);
                color: white;
                border-color: var(--primary-color);
                box-shadow: 0 0 0 5px rgba(74, 108, 247, 0.2);
            }
            
            .step.completed .step-icon {
                background-color: var(--success-color);
                color: white;
                border-color: var(--success-color);
            }
            
            /* Results container */
            .result-section {
                margin-bottom: 1.5rem;
            }
            
            .text-content {
                max-height: 300px;
                overflow-y: auto;
            }
        </style>
    </head>
    <body>
        <header class="app-header">
            <div class="container text-center">
                <h1>VisualStruct HD</h1>
                <p class="lead">Advanced Image Analysis with AI-Powered Structure Recognition</p>
            </div>
        </header>
        
        <div class="container">
            <div class="row mb-4">
                <div class="col-md-4 mb-3">
                    <div class="card h-100">
                        <div class="card-body">
                            <h5 class="card-title">Advanced OCR</h5>
                            <p class="card-text">Extract text from documents with high accuracy using enhanced OCR that works with complex layouts.</p>
                        </div>
                    </div>
                </div>
                <div class="col-md-4 mb-3">
                    <div class="card h-100">
                        <div class="card-body">
                            <h5 class="card-title">Object Detection</h5>
                            <p class="card-text">Identify and locate objects in images with precise bounding boxes and confidence scores.</p>
                        </div>
                    </div>
                </div>
                <div class="col-md-4 mb-3">
                    <div class="card h-100">
                        <div class="card-body">
                            <h5 class="card-title">Document Classification</h5>
                            <p class="card-text">Automatically determine document types for efficient processing of your image library.</p>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="card mb-4">
                <div class="card-body">
                    <div id="uploadSection">
                        <div id="uploadZone" class="upload-zone">
                            <div class="upload-icon">📁</div>
                            <h3>Upload Image</h3>
                            <p>Drag and drop your image here or click to browse</p>
                            <p class="text-secondary">Supports JPG, PNG, and WEBP (up to 30MB)</p>
                            <input type="file" id="fileInput" class="d-none" accept="image/*">
                        </div>
                        
                        <div id="selectedFile" class="alert alert-info d-none">
                            <p class="mb-0">Selected file: <span id="fileName"></span></p>
                        </div>
                        
                        <div id="errorAlert" class="alert alert-danger d-none">
                            <span id="errorMessage"></span>
                        </div>
                        
                        <div class="text-center">
                            <button id="analyzeBtn" class="btn btn-primary btn-lg" disabled>Analyze Image</button>
                        </div>
                    </div>
                </div>
            </div>
            
            <div id="loadingContainer" class="card mb-4 d-none">
                <div class="card-body">
                    <h4 class="card-title text-center mb-4">Processing Your Image</h4>
                    
                    <div class="mb-4">
                        <div class="d-flex justify-content-between mb-2">
                            <span>Upload Progress</span>
                            <span id="progressPercentage">0%</span>
                        </div>
                        <div class="progress">
                            <div id="progressBar" class="progress-bar progress-bar-striped progress-bar-animated" role="progressbar" style="width: 0%"></div>
                        </div>
                    </div>
                    
                    <div id="processingStage" class="text-center mb-4">Uploading image...</div>
                    
                    <div class="steps-container">
                        <div id="stepsProgress" class="steps-progress-bar"></div>
                        <div id="step1" class="step active">
                            <div class="step-icon">1</div>
                            <div class="step-label">Upload</div>
                        </div>
                        <div id="step2" class="step">
                            <div class="step-icon">2</div>
                            <div class="step-label">Process</div>
                        </div>
                        <div id="step3" class="step">
                            <div class="step-icon">3</div>
                            <div class="step-label">OCR</div>
                        </div>
                        <div id="step4" class="step">
                            <div class="step-icon">4</div>
                            <div class="step-label">Detect</div>
                        </div>
                        <div id="step5" class="step">
                            <div class="step-icon">5</div>
                            <div class="step-label">Analyze</div>
                        </div>
                    </div>
                </div>
            </div>
            
            <div id="resultsContainer" class="card mb-4 d-none">
                <div class="card-body">
                    <!-- Results will be populated here -->
                </div>
            </div>
        </div>
        
        <footer class="bg-light py-4 mt-5">
            <div class="container text-center">
                <p class="text-secondary mb-0">VisualStruct HD &copy; 2025 | Advanced image and document analysis</p>
            </div>
        </footer>
        
        <script>
            // Global error handler to catch JS errors
            window.onerror = function(message, source, lineno, colno, error) {
                try {
                    // Create error payload
                    const errorData = {
                        message: message || 'Unknown error',
                        url: source,
                        line: lineno,
                        column: colno,
                        stack: error && error.stack ? error.stack : null
                    };
                    
                    // Log to console
                    console.error("JavaScript error:", errorData);
                    
                    // Send to server
                    fetch('/log/js-error', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify(errorData)
                    }).catch(e => {
                        console.error("Error logging failed:", e);
                    });
                } catch (loggingError) {
                    console.error("Error in error handler:", loggingError);
                }
                
                return false;
            };
            
            // DOM Elements
            const fileInput = document.getElementById('fileInput');
            const uploadZone = document.getElementById('uploadZone');
            const analyzeBtn = document.getElementById('analyzeBtn');
            const selectedFile = document.getElementById('selectedFile');
            const fileName = document.getElementById('fileName');
            const loadingContainer = document.getElementById('loadingContainer');
            const uploadSection = document.getElementById('uploadSection');
            const resultsContainer = document.getElementById('resultsContainer');
            const progressBar = document.getElementById('progressBar');
            const progressPercentage = document.getElementById('progressPercentage');
            const processingStage = document.getElementById('processingStage');
            const stepsProgress = document.getElementById('stepsProgress');
            const step1 = document.getElementById('step1');
            const step2 = document.getElementById('step2');
            const step3 = document.getElementById('step3');
            const step4 = document.getElementById('step4');
            const step5 = document.getElementById('step5');
            const errorAlert = document.getElementById('errorAlert');
            const errorMessage = document.getElementById('errorMessage');
            
            // Currently selected file
            let currentFile = null;
            
            // Helper function to capitalize first letter
            function capitalize(s) {
                if (typeof s !== 'string') return '';
                return s.charAt(0).toUpperCase() + s.slice(1);
            }
            
            // Helper function to format text content
            function formatTextContent(text) {
                if (!text) return '<p class="text-muted"><em>No text detected</em></p>';
                if (typeof text === 'string') {
                    return text.split('\\n').map(line => `<p>${line}</p>`).join('');
                }
                return '<p class="text-muted"><em>Content available in structured format</em></p>';
            }
            
            // Function to reset UI to initial state
            function resetUI() {
                resultsContainer.classList.add('d-none');
                loadingContainer.classList.add('d-none');
                uploadSection.classList.remove('d-none');
                fileInput.value = '';
                currentFile = null;
                analyzeBtn.disabled = true;
                selectedFile.classList.add('d-none');
                hideError();
            }
            
            // Show error message
            function showError(message) {
                errorMessage.textContent = message;
                errorAlert.classList.remove('d-none');
            }
            
            // Hide error message
            function hideError() {
                errorAlert.classList.add('d-none');
            }
            
            // Event Listeners
            uploadZone.addEventListener('click', () => fileInput.click());
            fileInput.addEventListener('change', handleFileSelect);
            uploadZone.addEventListener('dragover', handleDragOver);
            uploadZone.addEventListener('dragleave', handleDragLeave);
            uploadZone.addEventListener('drop', handleDrop);
            analyzeBtn.addEventListener('click', uploadAndAnalyze);
            
            // Handle file selection
            function handleFileSelect(e) {
                const file = e.target.files[0];
                if (file) {
                    validateAndSetFile(file);
                }
            }
            
            // Handle drag over
            function handleDragOver(e) {
                e.preventDefault();
                e.stopPropagation();
                uploadZone.classList.add('dragover');
            }
            
            // Handle drag leave
            function handleDragLeave(e) {
                e.preventDefault();
                e.stopPropagation();
                uploadZone.classList.remove('dragover');
            }
            
            // Handle drop
            function handleDrop(e) {
                e.preventDefault();
                e.stopPropagation();
                uploadZone.classList.remove('dragover');
                
                if (e.dataTransfer.files.length) {
                    const file = e.dataTransfer.files[0];
                    validateAndSetFile(file);
                }
            }
            
            // Validate and set the file
            function validateAndSetFile(file) {
                // Hide previous errors
                hideError();
                
                // Check file type
                if (!file.type.startsWith('image/')) {
                    showError('Please select an image file.');
                    return;
                }
                
                // Check file size (max 30MB)
                const maxSize = 30 * 1024 * 1024; // 30MB in bytes
                if (file.size > maxSize) {
                    showError(`File size exceeds the maximum limit of 30MB. Your file is ${(file.size / (1024 * 1024)).toFixed(2)}MB.`);
                    return;
                }
                
                // Set current file and update UI
                currentFile = file;
                fileName.textContent = file.name;
                selectedFile.classList.remove('d-none');
                analyzeBtn.disabled = false;
            }
            
            // Upload and analyze function
            function uploadAndAnalyze() {
                if (!currentFile) {
                    showError('Please select a file first.');
                    return;
                }
                
                // Set up UI for processing
                analyzeBtn.disabled = true;
                uploadSection.classList.add('d-none');
                loadingContainer.classList.remove('d-none');
                progressBar.style.width = '0%';
                progressPercentage.textContent = '0%';
                stepsProgress.style.width = '0%';
                
                // Reset steps
                [step1, step2, step3, step4, step5].forEach(step => {
                    step.classList.remove('active', 'completed');
                });
                step1.classList.add('active');
                
                // Create FormData and append file
                const formData = new FormData();
                formData.append('file', currentFile);
                
                // Set up processing stages
                const stages = [
                    'Uploading image...',
                    'Processing image data...',
                    'Extracting text using OCR...',
                    'Detecting objects in image...',
                    'Generating structured analysis...'
                ];
                
                // XHR for upload with progress tracking
                const xhr = new XMLHttpRequest();
                xhr.open('POST', '/upload/', true);
                
                xhr.upload.onprogress = function(e) {
                    if (e.lengthComputable) {
                        const percent = (e.loaded / e.total) * 100;
                        const percentRounded = Math.round(percent);
                        progressBar.style.width = percent + '%';
                        progressPercentage.textContent = percentRounded + '%';
                        
                        if (percent >= 95) {
                            updateStage(1); // Move to processing stage
                        }
                    }
                };
                
                xhr.onreadystatechange = function() {
                    if (xhr.readyState === 4) {
                        if (xhr.status === 200) {
                            // Success - handle response
                            try {
                                const response = JSON.parse(xhr.responseText);
                                displayResults(response);
                                completeAllStages();
                            } catch (error) {
                                handleError('Failed to parse response. The server returned an invalid response.');
                            }
                        } else {
                            // Error handling
                            try {
                                const errorResponse = JSON.parse(xhr.responseText);
                                handleError(errorResponse.error || errorResponse.detail || 'Processing failed. Please try again.');
                            } catch (error) {
                                handleError('Processing failed with status: ' + xhr.status);
                            }
                        }
                    }
                };
                
                // Function to update processing stage
                function updateStage(stage) {
                    if (stage >= 0 && stage < stages.length) {
                        processingStage.textContent = stages[stage];
                        
                        // Update progress steps
                        const progressPercent = (stage / (stages.length - 1)) * 100;
                        stepsProgress.style.width = progressPercent + '%';
                        
                        // Mark previous steps as completed and set current step as active
                        for (let i = 1; i <= 5; i++) {
                            const stepElement = document.getElementById(`step${i}`);
                            if (i - 1 < stage) {
                                stepElement.classList.remove('active');
                                stepElement.classList.add('completed');
                            } else if (i - 1 === stage) {
                                stepElement.classList.add('active');
                                stepElement.classList.remove('completed');
                            } else {
                                stepElement.classList.remove('active', 'completed');
                            }
                        }
                    }
                }
                
                // Complete all processing stages for successful completion
                function completeAllStages() {
                    for (let stage = 1; stage < stages.length; stage++) {
                        setTimeout(() => updateStage(stage), stage * 500);
                    }
                }
                
                // Error handling function
                function handleError(message) {
                    loadingContainer.classList.add('d-none');
                    uploadSection.classList.remove('d-none');
                    analyzeBtn.disabled = false;
                    showError(message);
                }
                
                // Function to display results
                function displayResults(data) {
                    try {
                        // Delay to show all steps completing
                        setTimeout(() => {
                            try {
                                loadingContainer.classList.add('d-none');
                                resultsContainer.classList.remove('d-none');
                                
                                // Clear previous results
                                resultsContainer.innerHTML = '';
                                
                                // Create card body
                                const cardBody = document.createElement('div');
                                cardBody.classList.add('card-body');
                                
                                // Safety check
                                if (!data || !data.metadata) {
                                    throw new Error("Invalid response data");
                                }
                                
                                // Create structured output
                                const imageType = data.metadata.image_type || 'unknown';
                                
                                // Header
                                const header = document.createElement('h3');
                                header.classList.add('card-title', 'mb-4');
                                header.textContent = `Analysis Results: ${capitalize(imageType)}`;
                                cardBody.appendChild(header);
                                
                                // Metadata section
                                const metadataDiv = document.createElement('div');
                                metadataDiv.classList.add('result-section');
                                metadataDiv.innerHTML = `
                                    <h5>Image Information</h5>
                                    <ul class="list-group list-group-flush mb-3">
                                        <li class="list-group-item"><strong>Type:</strong> ${capitalize(imageType)}</li>
                                        <li class="list-group-item"><strong>Dimensions:</strong> ${data.metadata.width || 0} × ${data.metadata.height || 0}</li>
                                        <li class="list-group-item"><strong>File size:</strong> ${((data.metadata.size || 0) / (1024 * 1024)).toFixed(2)} MB</li>
                                    </ul>
                                `;
                                cardBody.appendChild(metadataDiv);
                                
                                // Summary
                                const summaryDiv = document.createElement('div');
                                summaryDiv.classList.add('result-section');
                                
                                // Ensure summary exists
                                const summaryText = data.summary && data.summary.description 
                                    ? data.summary.description 
                                    : 'No summary available';
                                
                                summaryDiv.innerHTML = `
                                    <h5>Summary</h5>
                                    <div class="card mb-3">
                                        <div class="card-body">${summaryText}</div>
                                    </div>
                                `;
                                cardBody.appendChild(summaryDiv);
                                
                                // Text content if available
                                if (data.text) {
                                    const textDiv = document.createElement('div');
                                    textDiv.classList.add('result-section');
                                    
                                    // Safely handle text content
                                    let formattedText = formatTextContent(data.text.content || '');
                                    
                                    textDiv.innerHTML = `
                                        <h5>Extracted Text</h5>
                                        <div class="card mb-3">
                                            <div class="card-body text-content">${formattedText}</div>
                                        </div>
                                    `;
                                    cardBody.appendChild(textDiv);
                                }
                                
                                // Objects detected
                                if (data.objects && data.objects.items && data.objects.items.length > 0) {
                                    const objectsDiv = document.createElement('div');
                                    objectsDiv.classList.add('result-section');
                                    
                                    objectsDiv.innerHTML = `<h5>Detected Objects</h5>`;
                                    
                                    const objectsList = document.createElement('ul');
                                    objectsList.classList.add('list-group', 'mb-3');
                                    
                                    data.objects.items.forEach(item => {
                                        if (item && item.label) {
                                            const li = document.createElement('li');
                                            li.classList.add('list-group-item');
                                            const confidence = item.confidence ? (item.confidence * 100).toFixed(1) : '?';
                                            li.innerHTML = `<strong>${capitalize(item.label)}</strong> <span class="badge bg-success">${confidence}% confidence</span>`;
                                            objectsList.appendChild(li);
                                        }
                                    });
                                    
                                    objectsDiv.appendChild(objectsList);
                                    cardBody.appendChild(objectsDiv);
                                }
                                
                                // Add a restart button
                                const restartDiv = document.createElement('div');
                                restartDiv.classList.add('text-center', 'mt-4', 'pt-3', 'border-top');
                                const restartBtn = document.createElement('button');
                                restartBtn.textContent = 'Analyze Another Image';
                                restartBtn.classList.add('btn', 'btn-primary', 'btn-lg');
                                restartBtn.onclick = resetUI;
                                restartDiv.appendChild(restartBtn);
                                cardBody.appendChild(restartDiv);
                                
                                // Append card body to results container
                                resultsContainer.appendChild(cardBody);
                                
                                // Scroll to results
                                resultsContainer.scrollIntoView({ behavior: 'smooth' });
                            } catch (innerError) {
                                console.error("Error displaying results:", innerError);
                                handleError("Failed to display results: " + innerError.message);
                            }
                        }, 2500);
                    } catch (outerError) {
                        console.error("Fatal error in displayResults:", outerError);
                        handleError("Could not process results: " + outerError.message);
                    }
                }
                
                // Start upload
                xhr.send(formData);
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