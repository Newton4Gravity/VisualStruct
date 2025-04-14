from flask import Flask, request, jsonify, render_template_string, Response
import io
import json
from PIL import Image, ImageOps
import asyncio

# Import only what we need
from api.routes import MAX_RESOLUTION, MAX_SIZE_MB, format_output, extract_text, detect_objects

app = Flask(__name__)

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
                <p>Processing your document...</p>
                <p class="upload-hint">This may take a few moments depending on file size</p>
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
                    
                    fetch('/upload/', {
                        method: 'POST',
                        body: formData
                    })
                    .then(response => {
                        if (!response.ok) {
                            return response.json().then(data => {
                                throw new Error(data.error || 'An error occurred during processing');
                            });
                        }
                        return response.json();
                    })
                    .then(data => {
                        // Hide loading screen
                        loadingContainer.style.display = 'none';
                        
                        // Display results (future implementation)
                        displayResults(data);
                    })
                    .catch(error => {
                        // Hide loading screen
                        loadingContainer.style.display = 'none';
                        
                        // Show form again with error
                        uploadForm.style.display = 'block';
                        showError(error.message || 'Failed to process file');
                    });
                });
                
                function displayResults(data) {
                    // For now, just show the raw JSON
                    resultsContainer.style.display = 'block';
                    resultsContainer.innerHTML = '<h3>Analysis Results</h3><pre>' + 
                        JSON.stringify(data, null, 2) + '</pre>';
                    
                    // Add a button to analyze another document
                    const newButton = document.createElement('button');
                    newButton.className = 'analyze-btn';
                    newButton.style.marginTop = '1rem';
                    newButton.textContent = 'Analyze Another Document';
                    newButton.addEventListener('click', function() {
                        // Reset form
                        uploadForm.reset();
                        uploadForm.style.display = 'block';
                        analyzeBtn.disabled = true;
                        selectedFile.style.display = 'none';
                        resultsContainer.style.display = 'none';
                    });
                    
                    resultsContainer.appendChild(newButton);
                }
            });
        </script>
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
            text_data = extract_text(image)
            object_data = detect_objects(image)
            
            # Format the results
            structured = format_output(image, text_data, object_data)
            
            # Add image metadata
            structured["metadata"].update({
                "filename": file.filename,
                "size": len(image_bytes),
                "original_size": len(image_bytes),
                "processed_size": image.width * image.height * 3  # Approximate size after processing
            })
            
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
