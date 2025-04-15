from flask import Flask, request, jsonify, render_template_string, Response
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

# Import error logger for structured error logging
from error_logger import app_logger, log_js_error, log_error, get_recent_errors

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
        <script>
            // Global error handler to catch and log JavaScript errors
            window.onerror = function(message, source, lineno, colno, error) {
                try {
                    // Create error payload
                    const errorData = {
                        message: message || 'Unknown error',
                        url: source,
                        line: lineno,
                        column: colno,
                        stack: error && error.stack ? error.stack : null,
                        userAgent: navigator.userAgent,
                        timestamp: new Date().toISOString()
                    };
                    
                    // Log to console
                    console.error('JavaScript error:', errorData);
                    
                    // Send to server log endpoint
                    fetch('/log/js-error', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                        },
                        body: JSON.stringify(errorData)
                    }).catch(err => {
                        console.error('Failed to log error to server:', err);
                    });
                    
                    // Don't prevent default error handling
                    return false;
                } catch (e) {
                    // Make sure our error handler doesn't cause more errors
                    console.error('Error in error handler:', e);
                    return false;
                }
            };
            
            // Also capture promise rejections
            window.addEventListener('unhandledrejection', function(event) {
                try {
                    const errorData = {
                        message: event.reason ? (event.reason.message || 'Unhandled Promise rejection') : 'Unhandled Promise rejection',
                        stack: event.reason && event.reason.stack ? event.reason.stack : null,
                        userAgent: navigator.userAgent,
                        timestamp: new Date().toISOString()
                    };
                    
                    console.error('Unhandled Promise rejection:', errorData);
                    
                    fetch('/log/js-error', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                        },
                        body: JSON.stringify(errorData)
                    }).catch(err => {
                        console.error('Failed to log promise rejection to server:', err);
                    });
                } catch (e) {
                    console.error('Error handling promise rejection:', e);
                }
            });
        </script>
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
                <h2 class="upload-title">Analyze Your Image</h2>
                
                <div class="error-alert" id="errorAlert">
                    <strong>Error:</strong> <span id="errorMessage"></span>
                </div>
                
                <div class="selected-file" id="selectedFile">
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="file-icon" viewBox="0 0 16 16">
                        <path d="M4 0h8a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V2a2 2 0 0 1 2-2zm0 1a1 1 0 0 0-1 1v12a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1V2a1 1 0 0 0-1-1H4z"/>
                        <path d="M6 11.5a.5.5 0 0 1 .5-.5h3a.5.5 0 0 1 0 1h-3a.5.5 0 0 1-.5-.5zM4 8a1 1 0 0 1 1-1h6a1 1 0 1 1 0 2H5a1 1 0 0 1-1-1z"/>
                    </svg>
                    <span id="fileName">filename.jpg</span>
                </div>
                
                <div class="upload-zone" id="uploadZone">
                    <input type="file" id="fileInput" accept="image/*">
                    <div class="upload-icon">
                        <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" fill="currentColor" viewBox="0 0 16 16">
                            <path d="M.5 9.9a.5.5 0 0 1 .5.5v2.5a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-2.5a.5.5 0 0 1 1 0v2.5a2 2 0 0 1-2 2H2a2 2 0 0 1-2-2v-2.5a.5.5 0 0 1 .5-.5"/>
                            <path d="M7.646 1.146a.5.5 0 0 1 .708 0l3 3a.5.5 0 0 1-.708.708L8.5 2.707V11.5a.5.5 0 0 1-1 0V2.707L5.354 4.854a.5.5 0 1 1-.708-.708z"/>
                        </svg>
                    </div>
                    <h3 class="upload-text">Drag & drop your image here</h3>
                    <p class="upload-hint">or click to browse your files</p>
                </div>
                
                <button id="analyzeBtn" class="analyze-btn" disabled>
                    Analyze Image
                </button>
            </div>
            
            <div class="loading-container" id="loadingContainer">
                <div class="loading-spinner"></div>
                <h3>Processing your image...</h3>
                <p>This might take a moment depending on the image size and complexity.</p>
                
                <div class="loading-progress">
                    <div class="progress-bar" id="progressBar"></div>
                </div>
                
                <div class="upload-steps">
                    <div class="upload-step" id="step1">1</div>
                    <div class="upload-step" id="step2">2</div>
                    <div class="upload-step" id="step3">3</div>
                    <div class="upload-step" id="step4">4</div>
                    <div class="upload-step" id="step5">5</div>
                    <div class="upload-steps-progress" id="stepsProgress"></div>
                </div>
                
                <p id="processingStage">Initializing...</p>
            </div>
            
            <div id="results-container">
                <!-- Results will be populated here -->
            </div>
            
            <footer class="footer">
                <p>VisualStruct HD &copy; 2025 | Advanced image and document analysis</p>
            </footer>
        </div>
        
        <script>
            // DOM Elements
            const fileInput = document.getElementById('fileInput');
            const uploadZone = document.getElementById('uploadZone');
            const analyzeBtn = document.getElementById('analyzeBtn');
            const selectedFile = document.getElementById('selectedFile');
            const fileName = document.getElementById('fileName');
            const loadingContainer = document.getElementById('loadingContainer');
            const resultsContainer = document.getElementById('results-container');
            
            // Define resetUI function at the beginning so it's available throughout the script
            const progressBar = document.getElementById('progressBar');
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
            
            // Helper functions that need to be defined before they're used
            
            // Function to reset UI to initial state
            function resetUI() {
                resultsContainer.style.display = 'none';
                uploadZone.style.display = 'block';
                fileInput.value = '';
                currentFile = null;
                analyzeBtn.disabled = true;
                selectedFile.style.display = 'none';
            }
            
            // Helper to capitalize first letter
            function capitalize(s) {
                if (typeof s !== 'string') return '';
                return s.charAt(0).toUpperCase() + s.slice(1);
            }
            
            // Function to format text content
            function formatTextContent(text) {
                if (!text) return '<p><em>No text detected</em></p>';
                // Handle text as a string
                if (typeof text === 'string') {
                    return text.split('\n').map(line => `<p>${line}</p>`).join('');
                }
                // If it's not a string, just return a placeholder
                return '<p><em>Content available in structured format</em></p>';
            }
            
            // Event Listeners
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
                selectedFile.style.display = 'block';
                analyzeBtn.disabled = false;
            }
            
            // Show error message
            function showError(message) {
                errorMessage.textContent = message;
                errorAlert.style.display = 'block';
                currentFile = null;
                selectedFile.style.display = 'none';
                analyzeBtn.disabled = true;
            }
            
            // Hide error message
            function hideError() {
                errorAlert.style.display = 'none';
            }
            
            // Upload and analyze function
            function uploadAndAnalyze() {
                if (!currentFile) {
                    showError('Please select a file first.');
                    return;
                }
                
                // Set up UI for processing
                analyzeBtn.disabled = true;
                uploadZone.style.display = 'none';
                selectedFile.style.display = 'none';
                loadingContainer.style.display = 'block';
                progressBar.style.width = '0%';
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
                        progressBar.style.width = percent + '%';
                        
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
                
                // Simulate multi-stage processing (would be handled server-side in reality)
                let currentStage = 0;
                function updateStage(stage) {
                    if (stage > currentStage) {
                        currentStage = stage;
                        processingStage.textContent = stages[currentStage];
                        
                        // Update progress steps
                        const progressPercent = (currentStage / (stages.length - 1)) * 100;
                        stepsProgress.style.width = progressPercent + '%';
                        
                        // Mark previous steps as completed and set current step as active
                        for (let i = 1; i <= 5; i++) {
                            const stepElement = document.getElementById(`step${i}`);
                            if (i - 1 < currentStage) {
                                stepElement.classList.remove('active');
                                stepElement.classList.add('completed');
                            } else if (i - 1 === currentStage) {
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
                    loadingContainer.style.display = 'none';
                    uploadZone.style.display = 'block';
                    showError(message);
                }
                
                // Function to display results
                function displayResults(data) {
                    try {
                        // Hide loading, show results
                        setTimeout(() => {
                            try {
                                loadingContainer.style.display = 'none';
                                resultsContainer.style.display = 'block';
                                
                                // Clear previous results
                                resultsContainer.innerHTML = '';
                                
                                // Safety check
                                if (!data || !data.metadata) {
                                    console.error("Invalid data structure", data);
                                    throw new Error("Invalid response data");
                                }
                                
                                // Create structured output
                                const imageType = data.metadata.image_type || 'unknown';
                                
                                // Header
                                const header = document.createElement('h2');
                                header.textContent = `Analysis Results: ${capitalize(imageType)}`;
                                
                                // Metadata section
                                const metadataDiv = document.createElement('div');
                                metadataDiv.classList.add('result-section');
                                metadataDiv.innerHTML = `
                                    <h3>Image Information</h3>
                                    <ul>
                                        <li><strong>Type:</strong> ${capitalize(imageType)}</li>
                                        <li><strong>Dimensions:</strong> ${data.metadata.width || 0} × ${data.metadata.height || 0}</li>
                                        <li><strong>File size:</strong> ${((data.metadata.size || 0) / (1024 * 1024)).toFixed(2)} MB</li>
                                    </ul>
                                `;
                                
                                // Summary
                                const summaryDiv = document.createElement('div');
                                summaryDiv.classList.add('result-section');
                                
                                // Ensure summary exists
                                const summaryText = data.summary && data.summary.description 
                                    ? data.summary.description 
                                    : 'No summary available';
                                
                                summaryDiv.innerHTML = `
                                    <h3>Summary</h3>
                                    <p>${summaryText}</p>
                                `;
                                
                                // Append main sections
                                resultsContainer.appendChild(header);
                                resultsContainer.appendChild(metadataDiv);
                                resultsContainer.appendChild(summaryDiv);
                                
                                // Text content if available
                                if (data.text) {
                                    const textDiv = document.createElement('div');
                                    textDiv.classList.add('result-section');
                                    
                                    // Safely handle text content
                                    let formattedText = formatTextContent(data.text.content || '');
                                    
                                    textDiv.innerHTML = `
                                        <h3>Extracted Text</h3>
                                        <div class="text-content">${formattedText}</div>
                                    `;
                                    resultsContainer.appendChild(textDiv);
                                }
                                
                                // Objects detected
                                if (data.objects && data.objects.items && data.objects.items.length > 0) {
                                    const objectsDiv = document.createElement('div');
                                    objectsDiv.classList.add('result-section');
                                    objectsDiv.innerHTML = `<h3>Detected Objects</h3>`;
                                    
                                    const objectsList = document.createElement('ul');
                                    data.objects.items.forEach(item => {
                                        if (item && item.label) {
                                            const li = document.createElement('li');
                                            const confidence = item.confidence ? (item.confidence * 100).toFixed(1) : '?';
                                            li.innerHTML = `<strong>${capitalize(item.label)}</strong> (${confidence}% confidence)`;
                                            objectsList.appendChild(li);
                                        }
                                    });
                                    
                                    objectsDiv.appendChild(objectsList);
                                    resultsContainer.appendChild(objectsDiv);
                                }
                                
                                // Add a restart button
                                const restartDiv = document.createElement('div');
                                restartDiv.classList.add('restart-section');
                                const restartBtn = document.createElement('button');
                                restartBtn.textContent = 'Analyze Another Image';
                                restartBtn.classList.add('analyze-btn');
                                restartBtn.onclick = function() {
                                    resetUI();
                                };
                                restartDiv.appendChild(restartBtn);
                                resultsContainer.appendChild(restartDiv);
                                
                                // Scroll to results
                                resultsContainer.scrollIntoView({ behavior: 'smooth' });
                            } catch (innerError) {
                                console.error("Error displaying results:", innerError);
                                handleError("Failed to display results: " + innerError.message);
                            }
                        }, 2500); // Delay to show all steps completing
                    } catch (outerError) {
                        console.error("Fatal error in displayResults:", outerError);
                        handleError("Could not process results: " + outerError.message);
                    }
                }
                
                // Helper to capitalize first letter
                function capitalize(s) {
                    if (typeof s !== 'string') return '';
                    return s.charAt(0).toUpperCase() + s.slice(1);
                }
                
                // Format text content for display
                function formatTextContent(text) {
                    if (!text) return '<p><em>No text detected</em></p>';
                    // Handle text as a string
                    if (typeof text === 'string') {
                        return text.split('\n').map(line => `<p>${line}</p>`).join('');
                    }
                    // If it's not a string, just return a placeholder
                    return '<p><em>Content available in structured format</em></p>';
                }
                
                // Start upload
                xhr.send(formData);
            }
        </script>
    </body>
    </html>
    '''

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