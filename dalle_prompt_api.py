from flask import Blueprint, request, jsonify, send_file, render_template_string
import os
import json
import tempfile
from datetime import datetime
from image_handler import resize_image, get_image_metadata, is_supported_format
from prompt_generator import generate_dalle_prompt, custom_prompt_for_portrait
from PIL import Image, ImageDraw, ImageFont

# Create uploads directory
UPLOAD_FOLDER = "uploads"
PROMPT_FOLDER = "prompts"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROMPT_FOLDER, exist_ok=True)

# Create a Blueprint instead of a Flask app
app = Blueprint('dalle_prompt', __name__)

@app.route('/')
def prompt_generator_ui():
    """
    Render a simple UI for the prompt generator
    """
    return render_template_string('''
    <!DOCTYPE html>
    <html lang="en" data-bs-theme="dark">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>VisualStruct HD - DALLE Prompt Generator</title>
        <link href="https://cdn.replit.com/agent/bootstrap-agent-dark-theme.min.css" rel="stylesheet">
        <style>
            .content-container {
                max-width: 900px;
                margin: 0 auto;
            }
            .style-selector {
                display: flex;
                flex-wrap: wrap;
                gap: 10px;
                margin-top: 15px;
            }
            .style-option {
                flex: 1;
                min-width: 120px;
                padding: 10px;
                border-radius: 8px;
                cursor: pointer;
                border: 2px solid var(--bs-border-color);
                text-align: center;
                transition: all 0.2s ease;
            }
            .style-option:hover {
                background-color: rgba(var(--bs-primary-rgb), 0.1);
                border-color: var(--bs-primary);
            }
            .style-option.selected {
                background-color: rgba(var(--bs-primary-rgb), 0.2);
                border-color: var(--bs-primary);
            }
            .result-container {
                margin-top: 25px;
                display: none;
            }
            .prompt-result {
                padding: 15px;
                background-color: var(--bs-dark);
                border-radius: 8px;
                margin-top: 15px;
            }
            .copy-btn {
                margin-top: 10px;
            }
            .preview-img {
                max-width: 100%;
                max-height: 300px;
                margin-top: 15px;
                border-radius: 8px;
            }
            .spinner-border {
                display: none;
            }
            /* Mobile-Friendly Navigation */
            .app-navigation {
                position: fixed;
                bottom: 0;
                left: 0;
                right: 0;
                background-color: var(--bs-dark);
                border-top: 1px solid var(--bs-gray-700);
                padding: 0.75rem 0;
                z-index: 1000;
                box-shadow: 0 -2px 10px rgba(0, 0, 0, 0.1);
                display: none;
            }
            .app-navigation .nav-item {
                flex: 1;
                text-align: center;
            }
            .app-navigation .nav-link {
                display: flex;
                flex-direction: column;
                align-items: center;
                padding: 0.5rem;
                color: var(--bs-gray-400);
                transition: all 0.2s ease;
            }
            .app-navigation .nav-link:hover,
            .app-navigation .nav-link.active {
                color: var(--bs-primary);
            }
            .app-navigation .nav-icon {
                font-size: 1.25rem;
                margin-bottom: 0.25rem;
            }
            .app-navigation .nav-text {
                font-size: 0.7rem;
            }
            .page-container {
                padding-bottom: 5rem;
            }
            /* Responsive adjustments */
            @media (max-width: 768px) {
                .app-navigation {
                    display: flex;
                }
                .style-option {
                    flex: 1 0 calc(50% - 10px);
                }
                .hidden-mobile {
                    display: none !important;
                }
                .container {
                    padding-left: 10px;
                    padding-right: 10px;
                }
            }
        </style>
    </head>
    <body>
        <!-- Header with navigation -->
        <header class="navbar navbar-expand-lg navbar-dark bg-dark">
            <div class="container">
                <a class="navbar-brand" href="/">
                    <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="currentColor" class="bi bi-grid-3x3-gap" viewBox="0 0 16 16">
                        <path d="M4 2v2H2V2h2zm1 12v-2a1 1 0 0 0-1-1H2a1 1 0 0 0-1 1v2a1 1 0 0 0 1 1h2a1 1 0 0 0 1-1zm0-5V7a1 1 0 0 0-1-1H2a1 1 0 0 0-1 1v2a1 1 0 0 0 1 1h2a1 1 0 0 0 1-1zm0-5V2a1 1 0 0 0-1-1H2a1 1 0 0 0-1 1v2a1 1 0 0 0 1 1h2a1 1 0 0 0 1-1zm5 10v-2a1 1 0 0 0-1-1H7a1 1 0 0 0-1 1v2a1 1 0 0 0 1 1h2a1 1 0 0 0 1-1zm0-5V7a1 1 0 0 0-1-1H7a1 1 0 0 0-1 1v2a1 1 0 0 0 1 1h2a1 1 0 0 0 1-1zm0-5V2a1 1 0 0 0-1-1H7a1 1 0 0 0-1 1v2a1 1 0 0 0 1 1h2a1 1 0 0 0 1-1zM9 2v2H7V2h2zm5 0v2h-2V2h2zM4 7v2H2V7h2zm5 0v2H7V7h2zm5 0v2h-2V7h2zM4 12v2H2v-2h2zm5 0v2H7v-2h2zm5 0v2h-2v-2h2zM12 1a1 1 0 0 0-1 1v2a1 1 0 0 0 1 1h2a1 1 0 0 0 1-1V2a1 1 0 0 0-1-1h-2zm-1 6a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v2a1 1 0 0 1-1 1h-2a1 1 0 0 1-1-1V7zm1 4a1 1 0 0 0-1 1v2a1 1 0 0 0 1 1h2a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1h-2z"/>
                    </svg>
                    <span class="ms-2">VisualStruct</span>
                </a>
                <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav">
                    <span class="navbar-toggler-icon"></span>
                </button>
                <div class="collapse navbar-collapse" id="navbarNav">
                    <ul class="navbar-nav ms-auto">
                        <li class="nav-item">
                            <a class="nav-link" href="/">
                                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-house me-1" viewBox="0 0 16 16">
                                    <path d="M8.707 1.5a1 1 0 0 0-1.414 0L.646 8.146a.5.5 0 0 0 .708.708L2 8.207V13.5A1.5 1.5 0 0 0 3.5 15h9a1.5 1.5 0 0 0 1.5-1.5V8.207l.646.647a.5.5 0 0 0 .708-.708L13 5.793V2.5a.5.5 0 0 0-.5-.5h-1a.5.5 0 0 0-.5.5v1.293L8.707 1.5ZM13 7.207V13.5a.5.5 0 0 1-.5.5h-9a.5.5 0 0 1-.5-.5V7.207l5-5 5 5Z"/>
                                </svg>
                                Home
                            </a>
                        </li>
                        <li class="nav-item">
                            <a class="nav-link" href="/app">
                                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-file-earmark-text me-1" viewBox="0 0 16 16">
                                    <path d="M5.5 7a.5.5 0 0 0 0 1h5a.5.5 0 0 0 0-1h-5zM5 9.5a.5.5 0 0 1 .5-.5h5a.5.5 0 0 1 0 1h-5a.5.5 0 0 1-.5-.5zm0 2a.5.5 0 0 1 .5-.5h2a.5.5 0 0 1 0 1h-2a.5.5 0 0 1-.5-.5z"/>
                                    <path d="M9.5 0H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V4.5L9.5 0zm0 1v2A1.5 1.5 0 0 0 11 4.5h2V14a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V2a1 1 0 0 1 1-1h5.5z"/>
                                </svg>
                                Analyze
                            </a>
                        </li>
                        <li class="nav-item">
                            <a class="nav-link" href="/dashboard">
                                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-speedometer2 me-1" viewBox="0 0 16 16">
                                    <path d="M8 4a.5.5 0 0 1 .5.5V6a.5.5 0 0 1-1 0V4.5A.5.5 0 0 1 8 4zM3.732 5.732a.5.5 0 0 1 .707 0l.915.914a.5.5 0 1 1-.708.708l-.914-.915a.5.5 0 0 1 0-.707zM2 10a.5.5 0 0 1 .5-.5h1.586a.5.5 0 0 1 0 1H2.5A.5.5 0 0 1 2 10zm9.5 0a.5.5 0 0 1 .5-.5h1.5a.5.5 0 0 1 0 1H12a.5.5 0 0 1-.5-.5zm.754-4.246a.389.389 0 0 0-.527-.02L7.547 9.31a.91.91 0 1 0 1.302 1.258l3.434-4.297a.389.389 0 0 0-.029-.518z"/>
                                    <path fill-rule="evenodd" d="M0 10a8 8 0 1 1 15.547 2.661c-.442 1.253-1.845 1.602-2.932 1.25C11.309 13.488 9.475 13 8 13c-1.474 0-3.31.488-4.615.911-1.087.352-2.49.003-2.932-1.25A7.988 7.988 0 0 1 0 10zm8-7a7 7 0 0 0-6.603 9.329c.203.575.923.876 1.68.63C4.397 12.533 6.358 12 8 12s3.604.532 4.923.96c.757.245 1.477-.056 1.68-.631A7 7 0 0 0 8 3z"/>
                                </svg>
                                Dashboard
                            </a>
                        </li>
                        <li class="nav-item">
                            <a class="nav-link active" href="/dalle/">
                                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-palette me-1" viewBox="0 0 16 16">
                                    <path d="M8 5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3zm4 3a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3zM5.5 7a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0zm.5 6a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3z"/>
                                    <path d="M16 8c0 3.15-1.866 2.585-3.567 2.07C11.42 9.763 10.465 9.473 10 10c-.603.683-.475 1.819-.351 2.92C9.826 14.495 9.996 16 8 16a8 8 0 1 1 8-8zm-8 7c.611 0 .654-.171.655-.176.078-.146.124-.464.07-1.119-.014-.168-.037-.37-.061-.591-.052-.464-.112-1.005-.118-1.462-.01-.707.083-1.61.704-2.314.369-.417.845-.578 1.272-.618.404-.038.812.026 1.16.104.343.077.702.186 1.025.284l.028.008c.346.105.658.199.953.266.653.148.904.083.991.024C14.717 9.38 15 9.161 15 8a7 7 0 1 0-7 7z"/>
                                </svg>
                                Prompts
                            </a>
                        </li>
                    </ul>
                </div>
            </div>
        </header>

        <div class="container py-4 page-container">
            <!-- Page Header -->
            <div class="pb-3 mb-4 border-bottom">
                <div class="d-flex align-items-center">
                    <svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" fill="currentColor" class="bi bi-palette me-2 text-primary" viewBox="0 0 16 16">
                        <path d="M8 5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3zm4 3a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3zM5.5 7a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0zm.5 6a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3z"/>
                        <path d="M16 8c0 3.15-1.866 2.585-3.567 2.07C11.42 9.763 10.465 9.473 10 10c-.603.683-.475 1.819-.351 2.92C9.826 14.495 9.996 16 8 16a8 8 0 1 1 8-8zm-8 7c.611 0 .654-.171.655-.176.078-.146.124-.464.07-1.119-.014-.168-.037-.37-.061-.591-.052-.464-.112-1.005-.118-1.462-.01-.707.083-1.61.704-2.314.369-.417.845-.578 1.272-.618.404-.038.812.026 1.16.104.343.077.702.186 1.025.284l.028.008c.346.105.658.199.953.266.653.148.904.083.991.024C14.717 9.38 15 9.161 15 8a7 7 0 1 0-7 7z"/>
                    </svg>
                    <h1 class="fs-4 mb-0">DALL-E Prompt Generator</h1>
                    <span class="ms-2 badge bg-secondary">VisualStruct HD</span>
                </div>
                <p class="text-muted mt-2 mb-0">Generate optimized prompts for AI image generation from your VisualStruct analysis</p>
            </div>

            <div class="content-container">
                <div class="row">
                    <div class="col-md-12">
                        <div class="card">
                            <div class="card-body">
                                <h5 class="card-title">Generate AI Art Prompts</h5>
                                <p class="card-text">Upload an image and its VisualStruct analysis to generate optimized prompts for AI image generation.</p>
                                <div class="alert alert-info mb-3">
                                    <h6 class="alert-heading">How to use:</h6>
                                    <ol class="mb-0">
                                        <li>First analyze an image in the main VisualStruct tool</li>
                                        <li>When the analysis is complete, save both the image and the JSON output</li>
                                        <li>Upload both files here, select a style, and generate your prompt</li>
                                        <li>Use the generated prompt with any text-to-image AI tool (Stable Diffusion, Midjourney, etc.)</li>
                                    </ol>
                                </div>
                                
                                <form id="promptForm" enctype="multipart/form-data">
                                    <div class="mb-3">
                                        <label for="imageUpload" class="form-label">Image</label>
                                        <input class="form-control" type="file" id="imageUpload" name="image" accept="image/*">
                                    </div>
                                    <div class="mb-3">
                                        <label for="jsonUpload" class="form-label">Analysis JSON</label>
                                        <input class="form-control" type="file" id="jsonUpload" name="json_metadata" accept="application/json">
                                        <div class="form-text">Upload the JSON analysis from VisualStruct</div>
                                    </div>
                                    
                                    <div class="mb-3">
                                        <label class="form-label">Select Style</label>
                                        <div class="style-selector">
                                            <div class="style-option selected" data-style="default">
                                                <div>Default</div>
                                                <small class="text-muted">Realistic, professional</small>
                                            </div>
                                            <div class="style-option" data-style="cinematic">
                                                <div>Cinematic</div>
                                                <small class="text-muted">Dramatic lighting</small>
                                            </div>
                                            <div class="style-option" data-style="minimal">
                                                <div>Minimal</div>
                                                <small class="text-muted">Clean background</small>
                                            </div>
                                            <div class="style-option" data-style="ghibli">
                                                <div>Ghibli</div>
                                                <small class="text-muted">Whimsical style</small>
                                            </div>
                                        </div>
                                        <input type="hidden" name="style" id="styleInput" value="default">
                                    </div>
                                    
                                    <button type="submit" class="btn btn-primary">
                                        <span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span>
                                        Generate Prompt
                                    </button>
                                </form>
                            </div>
                        </div>
                        
                        <div class="result-container" id="resultContainer">
                            <div class="card mt-4">
                                <div class="card-body">
                                    <h5 class="card-title">Generated Prompt</h5>
                                    <div class="row">
                                        <div class="col-md-6">
                                            <div class="prompt-result">
                                                <div id="promptResult" class="font-monospace"></div>
                                                <button class="btn btn-sm btn-outline-primary copy-btn" onclick="copyPrompt()">Copy to Clipboard</button>
                                            </div>
                                        </div>
                                        <div class="col-md-6 text-center">
                                            <div class="card card-body">
                                                <p class="text-muted mb-2">Original Image</p>
                                                <img id="previewImg" class="preview-img" alt="Preview" />
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <script>
            // Style selection
            document.querySelectorAll('.style-option').forEach(option => {
                option.addEventListener('click', function() {
                    document.querySelectorAll('.style-option').forEach(opt => {
                        opt.classList.remove('selected');
                    });
                    this.classList.add('selected');
                    document.getElementById('styleInput').value = this.dataset.style;
                });
            });
            
            // Form submission
            document.getElementById('promptForm').addEventListener('submit', function(e) {
                e.preventDefault();
                
                const formData = new FormData(this);
                const spinner = document.querySelector('.spinner-border');
                const submitBtn = document.querySelector('button[type="submit"]');
                
                // Show loading state
                spinner.style.display = 'inline-block';
                submitBtn.disabled = true;
                
                fetch('/dalle/generate_prompt', {
                    method: 'POST',
                    body: formData
                })
                .then(response => response.json())
                .then(data => {
                    // Hide loading state
                    spinner.style.display = 'none';
                    submitBtn.disabled = false;
                    
                    // Show results
                    document.getElementById('promptResult').textContent = data.prompt;
                    document.getElementById('previewImg').src = data.image_url;
                    document.getElementById('resultContainer').style.display = 'block';
                    
                    // Scroll to results
                    document.getElementById('resultContainer').scrollIntoView({ behavior: 'smooth' });
                })
                .catch(error => {
                    console.error('Error:', error);
                    spinner.style.display = 'none';
                    submitBtn.disabled = false;
                    alert('Error generating prompt. Please try again.');
                });
            });
            
            // Copy prompt to clipboard - compatible approach
            function copyPrompt() {
                const promptText = document.getElementById('promptResult').textContent;
                
                // Create a temporary textarea element to copy from
                const textarea = document.createElement('textarea');
                textarea.value = promptText;
                textarea.setAttribute('readonly', ''); // Make it readonly to be tamper-proof
                textarea.style.position = 'absolute';
                textarea.style.left = '-9999px'; // Move outside the screen to make it invisible
                document.body.appendChild(textarea);
                
                // Select the text field
                textarea.select();
                textarea.setSelectionRange(0, textarea.value.length); // For mobile devices
                
                // Execute copy command
                let successful = false;
                try {
                    successful = document.execCommand('copy');
                } catch(err) {
                    console.error('Unable to copy: ', err);
                }
                
                // Remove the temporary element
                document.body.removeChild(textarea);
                
                // Show success or error message
                const copyBtn = document.querySelector('.copy-btn');
                if (successful) {
                    copyBtn.textContent = 'Copied!';
                    setTimeout(() => {
                        copyBtn.textContent = 'Copy to Clipboard';
                    }, 2000);
                } else {
                    copyBtn.textContent = 'Failed to copy';
                    setTimeout(() => {
                        copyBtn.textContent = 'Copy to Clipboard';
                    }, 2000);
                }
            }
        </script>
        
        <!-- Mobile Navigation Bar -->
        <nav class="app-navigation">
            <ul class="nav">
                <li class="nav-item">
                    <a class="nav-link" href="/">
                        <div class="nav-icon">
                            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-house-fill" viewBox="0 0 16 16">
                                <path d="m8 3.293 6 6V13.5a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 2 13.5V9.293l6-6zm5-.793V6l-2-2V2.5a.5.5 0 0 1 .5-.5h1a.5.5 0 0 1 .5.5z"/>
                                <path d="M7.293 1.5a1 1 0 0 1 1.414 0l6.647 6.646a.5.5 0 0 1-.708.708L8 2.207 1.354 8.854a.5.5 0 1 1-.708-.708L7.293 1.5z"/>
                            </svg>
                        </div>
                        <div class="nav-text">Home</div>
                    </a>
                </li>
                <li class="nav-item">
                    <a class="nav-link active" href="/dalle/">
                        <div class="nav-icon">
                            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-palette-fill" viewBox="0 0 16 16">
                                <path d="M12.433 10.07C14.133 10.585 16 11.15 16 8a8 8 0 1 0-8 8c1.996 0 1.826-1.504 1.649-3.08-.124-1.101-.252-2.237.351-2.92.465-.527 1.42-.237 2.433.07zM8 5a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zm4.5 3a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zM5 6.5a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0zm.5 6.5a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3z"/>
                            </svg>
                        </div>
                        <div class="nav-text">Prompts</div>
                    </a>
                </li>
                <li class="nav-item">
                    <a class="nav-link" href="#" id="mobile-upload-button">
                        <div class="nav-icon">
                            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-cloud-upload-fill" viewBox="0 0 16 16">
                                <path fill-rule="evenodd" d="M8 0a5.53 5.53 0 0 0-3.594 1.342c-.766.66-1.321 1.52-1.464 2.383C1.266 4.095 0 5.555 0 7.318 0 9.366 1.708 11 3.781 11H7.5V5.707L5.354 7.854a.5.5 0 1 1-.708-.708l3-3a.5.5 0 0 1 .708 0l3 3a.5.5 0 0 1-.708.708L8.5 5.707V11h4.188C14.502 11 16 9.57 16 7.773c0-1.636-1.242-2.969-2.834-3.194C12.923 1.999 10.69 0 8 0zm-.5 14.5V11h1v3.5a.5.5 0 0 1-1 0z"/>
                            </svg>
                        </div>
                        <div class="nav-text">Upload</div>
                    </a>
                </li>
                <li class="nav-item">
                    <a class="nav-link" href="#" id="mobile-info-button">
                        <div class="nav-icon">
                            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-info-circle-fill" viewBox="0 0 16 16">
                                <path d="M8 16A8 8 0 1 0 8 0a8 8 0 0 0 0 16zm.93-9.412-1 4.705c-.07.34.029.533.304.533.194 0 .487-.07.686-.246l-.088.416c-.287.346-.92.598-1.465.598-.703 0-1.002-.422-.808-1.319l.738-3.468c.064-.293.006-.399-.287-.47l-.451-.081.082-.381 2.29-.287zM8 5.5a1 1 0 1 1 0-2 1 1 0 0 1 0 2z"/>
                            </svg>
                        </div>
                        <div class="nav-text">About</div>
                    </a>
                </li>
            </ul>
        </nav>
        
        <!-- Info Modal -->
        <div class="modal fade" id="info-modal" tabindex="-1" aria-labelledby="info-modal-label" aria-hidden="true">
            <div class="modal-dialog">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title" id="info-modal-label">About DALL-E Prompt Generator</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
                    </div>
                    <div class="modal-body">
                        <p>The DALL-E Prompt Generator creates optimized text prompts for AI image generation based on your existing images.</p>
                        <ul>
                            <li>Upload an image and its VisualStruct analysis</li>
                            <li>Choose from different style presets</li>
                            <li>Copy the generated prompt to use with DALL-E, Midjourney, Stable Diffusion, etc.</li>
                            <li>No API keys or external services required</li>
                        </ul>
                        <p>The generator uses computer vision techniques to analyze image content and structure it into effective prompts.</p>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Close</button>
                    </div>
                </div>
            </div>
        </div>
        
        <script>
            // Initialize mobile navigation
            document.addEventListener('DOMContentLoaded', function() {
                // Handle mobile upload button click
                const mobileUploadButton = document.getElementById('mobile-upload-button');
                if (mobileUploadButton) {
                    mobileUploadButton.addEventListener('click', function(e) {
                        e.preventDefault();
                        
                        // Focus on the image upload field
                        document.getElementById('imageUpload').scrollIntoView({ behavior: 'smooth' });
                        setTimeout(() => {
                            document.getElementById('imageUpload').click();
                        }, 500);
                    });
                }

                // Handle mobile info button click
                const mobileInfoButton = document.getElementById('mobile-info-button');
                if (mobileInfoButton) {
                    mobileInfoButton.addEventListener('click', function(e) {
                        e.preventDefault();
                        
                        // Show the info modal
                        const infoModal = new bootstrap.Modal(document.getElementById('info-modal'));
                        infoModal.show();
                    });
                }
            });
        </script>
    </body>
    </html>
    ''')

@app.route('/generate_prompt', methods=['POST'])
def generate_prompt():
    """
    Generate a DALL-E prompt based on image analysis
    """
    try:
        # Check if files were uploaded
        if 'image' not in request.files or 'json_metadata' not in request.files:
            return jsonify({"error": "Missing image or JSON metadata"}), 400
            
        image_file = request.files['image']
        json_file = request.files['json_metadata']
        style = request.form.get('style', 'default')
        
        # Check if files are empty
        if image_file.filename == '' or json_file.filename == '':
            return jsonify({"error": "No file selected"}), 400
            
        # Create temporary files
        image_path = os.path.join(UPLOAD_FOLDER, f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{image_file.filename}")
        image_file.save(image_path)
        
        # Save and parse JSON
        json_path = os.path.join(UPLOAD_FOLDER, f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{json_file.filename}")
        json_file.save(json_path)
        
        # Process image
        resized_path = os.path.join(UPLOAD_FOLDER, f"resized_{os.path.basename(image_path)}")
        resize_image(image_path, resized_path)
        
        # Get image metadata
        metadata = get_image_metadata(resized_path)
        
        # Parse JSON
        with open(json_path, 'r') as f:
            analysis_data = json.load(f)
        
        # Generate prompt based on image type
        image_type = analysis_data.get("metadata", {}).get("document_type", "unknown")
        prompt = ""
        
        if image_type == "portrait":
            prompt = custom_prompt_for_portrait(
                metadata,
                analysis_data.get("summary", {}),
                analysis_data.get("text_content", {}),
                analysis_data.get("visual_content", {}),
                style
            )
        else:
            prompt = generate_dalle_prompt(
                metadata,
                analysis_data.get("summary", {}),
                analysis_data.get("text_content", {}),
                analysis_data.get("visual_content", {}),
                context=image_type,
                style=style
            )
        
        # Save the prompt to a text file
        prompt_path = os.path.join(PROMPT_FOLDER, f"{datetime.now().strftime('%Y%m%d%H%M%S')}_prompt.txt")
        with open(prompt_path, 'w') as f:
            f.write(prompt)
        
        # Create a text preview image (for demonstration)
        preview_image_path = create_prompt_preview(prompt, resized_path)
        
        return jsonify({
            "prompt": prompt,
            "image_url": f"/dalle/preview/{os.path.basename(preview_image_path)}",
            "metadata": metadata
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/preview/<filename>')
def serve_preview(filename):
    """
    Serve a preview image
    """
    return send_file(os.path.join(UPLOAD_FOLDER, filename))

def create_prompt_preview(prompt, image_path):
    """
    Create a preview image with the prompt text overlaid
    
    Args:
        prompt (str): The prompt text
        image_path (str): Path to the image
        
    Returns:
        str: Path to the preview image
    """
    # Load the image
    img = Image.open(image_path)
    
    # Create a new image with space for the prompt
    preview_height = img.height + 200  # Add space for text
    preview = Image.new('RGB', (img.width, preview_height), (30, 30, 30))
    preview.paste(img, (0, 0))
    
    # Add prompt text
    draw = ImageDraw.Draw(preview)
    
    # Try to use a nice font, fall back to default
    try:
        font = ImageFont.truetype("arial.ttf", 20)
    except:
        font = ImageFont.load_default()
    
    # Wrap text to fit the image width
    max_width = img.width - 20
    lines = []
    words = prompt.split()
    current_line = words[0]
    
    for word in words[1:]:
        # Check if adding the word exceeds the max width
        test_line = current_line + " " + word
        text_width = draw.textlength(test_line, font=font)
        
        if text_width <= max_width:
            current_line = test_line
        else:
            lines.append(current_line)
            current_line = word
    
    lines.append(current_line)  # Add the last line
    
    # Draw the text
    y_position = img.height + 20
    for line in lines:
        draw.text((10, y_position), line, fill=(200, 200, 200), font=font)
        y_position += 30
    
    # Save the preview
    preview_path = os.path.join(UPLOAD_FOLDER, f"preview_{os.path.basename(image_path)}")
    preview.save(preview_path)
    
    return preview_path

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)