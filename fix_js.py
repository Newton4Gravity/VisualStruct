import re

# Read the current main.py
with open('main.py', 'r') as f:
    content = f.read()

# Find the HTML template
template_start = "def index():"
template_end = "'''\n\n# Define constants for file handling"

start_idx = content.find(template_start)
end_idx = content.find(template_end) + len("'''")

if start_idx != -1 and end_idx != -1:
    before_template = content[:start_idx + len(template_start)]
    template = content[start_idx + len(template_start):end_idx]
    after_template = content[end_idx:]
    
    # Create a new updated template with fixed JavaScript
    fixed_template = '''
    """Flask route for the main index page"""
    return '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>VisualStruct - Advanced Image Analysis</title>
    <link href="https://cdn.replit.com/agent/bootstrap-agent-dark-theme.min.css" rel="stylesheet">
    <style>
        body {
            padding: 30px;
            max-width: 1200px;
            margin: 0 auto;
            color: #e6e6e6;
        }
        .main-container {
            background-color: rgba(40, 44, 52, 0.7);
            padding: 30px;
            border-radius: 12px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.2);
            backdrop-filter: blur(10px);
        }
        .upload-container {
            border: 2px dashed rgba(120, 130, 140, 0.5);
            border-radius: 8px;
            padding: 40px 20px;
            text-align: center;
            cursor: pointer;
            transition: all 0.3s ease;
            margin-bottom: 30px;
        }
        .upload-container:hover, .upload-container.active {
            border-color: #5cb85c;
            background-color: rgba(92, 184, 92, 0.05);
        }
        .upload-icon {
            font-size: 48px;
            margin-bottom: 15px;
            color: #5cb85c;
        }
        .file-input {
            display: none;
        }
        .analyze-btn {
            background-color: #5cb85c;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 16px;
            margin-top: 20px;
            transition: all 0.2s ease;
        }
        .analyze-btn:hover {
            background-color: #4cae4c;
        }
        .analyze-btn:disabled {
            background-color: #cccccc;
            cursor: not-allowed;
        }
        .selected-file {
            background-color: rgba(40, 167, 69, 0.1);
            border: 1px solid rgba(40, 167, 69, 0.3);
            border-radius: 4px;
            padding: 10px 15px;
            margin-top: 15px;
            display: none;
        }
        .error-alert {
            background-color: rgba(220, 53, 69, 0.1);
            color: #ff6b6b;
            border: 1px solid rgba(220, 53, 69, 0.3);
            border-radius: 4px;
            padding: 15px;
            margin: 15px 0;
            display: none;
        }
        .processing-container {
            display: none;
            margin-top: 30px;
        }
        .results-container {
            display: none;
            margin-top: 30px;
        }
        .result-section {
            background-color: rgba(60, 64, 72, 0.7);
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 25px;
        }
        .result-section h3 {
            margin-top: 0;
            color: #5cb85c;
            border-bottom: 1px solid rgba(92, 184, 92, 0.3);
            padding-bottom: 10px;
        }
        .text-content {
            max-height: 300px;
            overflow-y: auto;
            background-color: rgba(40, 44, 52, 0.5);
            padding: 15px;
            border-radius: 4px;
            font-family: monospace;
        }
        .progress-bar-container {
            height: 10px;
            background-color: rgba(120, 130, 140, 0.2);
            border-radius: 5px;
            margin: 20px 0;
            overflow: hidden;
        }
        .progress-bar {
            height: 100%;
            background-color: #5cb85c;
            width: 0%;
            transition: width 0.5s ease;
        }
        .processing-stage {
            margin-top: 10px;
            color: #5cb85c;
            font-weight: bold;
        }
        .steps-progress-container {
            height: 6px;
            background-color: rgba(120, 130, 140, 0.2);
            border-radius: 3px;
            margin: 30px 0 20px;
            overflow: hidden;
        }
        .steps-progress {
            height: 100%;
            background-color: #5cb85c;
            width: 0%;
            transition: width 0.3s ease;
        }
        .steps {
            display: flex;
            justify-content: space-between;
            position: relative;
            margin-bottom: 40px;
        }
        .step {
            width: 30px;
            height: 30px;
            border-radius: 50%;
            background-color: rgba(120, 130, 140, 0.2);
            display: flex;
            align-items: center;
            justify-content: center;
            position: relative;
            z-index: 2;
        }
        .step.active {
            background-color: #5cb85c;
            color: white;
        }
        .step.completed {
            background-color: #28a745;
            color: white;
        }
        .step.completed::after {
            content: "✓";
            font-size: 16px;
        }
        .step-label {
            position: absolute;
            top: 40px;
            left: 50%;
            transform: translateX(-50%);
            font-size: 12px;
            white-space: nowrap;
            color: rgba(230, 230, 230, 0.7);
        }
        .restart-section {
            text-align: center;
            margin-top: 30px;
        }
        @keyframes pulse {
            0% { transform: scale(1); }
            50% { transform: scale(1.05); }
            100% { transform: scale(1); }
        }
        .pulsate {
            animation: pulse 2s infinite;
        }
    </style>
</head>
<body>
    <div class="main-container">
        <h1 class="text-center mb-4">VisualStruct HD</h1>
        <p class="text-center mb-4">Upload an image for advanced visual analysis including OCR, object detection, and structural understanding.</p>
        
        <!-- Error alert -->
        <div class="error-alert" id="errorAlert">
            <span id="errorMessage"></span>
        </div>
        
        <!-- Upload Zone -->
        <div class="upload-container" id="uploadZone">
            <div class="upload-icon">📷</div>
            <h3>Drag & Drop or Click to Upload</h3>
            <p>Supports JPG, PNG or WEBP files up to 30MB</p>
            <input type="file" id="fileInput" class="file-input" accept="image/*">
            
            <!-- Selected file info -->
            <div class="selected-file" id="selectedFile">
                <span id="fileName"></span>
            </div>
            
            <button class="analyze-btn" id="analyzeBtn" disabled>Analyze Image</button>
        </div>
        
        <!-- Processing UI -->
        <div class="processing-container" id="loadingContainer">
            <h3>Processing Your Image</h3>
            
            <!-- Progress steps -->
            <div class="steps">
                <div class="step active" id="step1">1</div>
                <div class="step" id="step2">2</div>
                <div class="step" id="step3">3</div>
                <div class="step" id="step4">4</div>
                <div class="step" id="step5">5</div>
            </div>
            
            <div class="steps-progress-container">
                <div class="steps-progress" id="stepsProgress"></div>
            </div>
            
            <div class="processing-stage" id="processingStage">Uploading image...</div>
            
            <div class="progress-bar-container">
                <div class="progress-bar" id="progressBar"></div>
            </div>
        </div>
        
        <!-- Results Section -->
        <div class="results-container" id="resultsContainer">
            <!-- Results will be dynamically inserted here -->
        </div>
    </div>

    <script>
        // Wait for DOM to load
        document.addEventListener('DOMContentLoaded', function() {
            // Define elements
            const uploadZone = document.getElementById('uploadZone');
            const fileInput = document.getElementById('fileInput');
            const analyzeBtn = document.getElementById('analyzeBtn');
            const fileName = document.getElementById('fileName');
            const selectedFile = document.getElementById('selectedFile');
            const errorAlert = document.getElementById('errorAlert');
            const errorMessage = document.getElementById('errorMessage');
            const loadingContainer = document.getElementById('loadingContainer');
            const progressBar = document.getElementById('progressBar');
            const resultsContainer = document.getElementById('resultsContainer');
            const processingStage = document.getElementById('processingStage');
            const stepsProgress = document.getElementById('stepsProgress');
            
            // Steps elements
            const step1 = document.getElementById('step1');
            const step2 = document.getElementById('step2');
            const step3 = document.getElementById('step3');
            const step4 = document.getElementById('step4');
            const step5 = document.getElementById('step5');
            
            // Current file to upload
            let currentFile = null;
            
            // Add event listeners
            uploadZone.addEventListener('click', function() {
                fileInput.click();
            });
            
            fileInput.addEventListener('change', function() {
                handleFileSelect(this.files);
            });
            
            uploadZone.addEventListener('dragover', function(e) {
                e.preventDefault();
                e.stopPropagation();
                this.classList.add('active');
            });
            
            uploadZone.addEventListener('dragleave', function(e) {
                e.preventDefault();
                e.stopPropagation();
                this.classList.remove('active');
            });
            
            uploadZone.addEventListener('drop', function(e) {
                e.preventDefault();
                e.stopPropagation();
                this.classList.remove('active');
                
                if (e.dataTransfer.files.length) {
                    handleFileSelect(e.dataTransfer.files);
                }
            });
            
            analyzeBtn.addEventListener('click', function() {
                uploadAndAnalyze();
            });
            
            // Handle file selection
            function handleFileSelect(files) {
                // Hide any previous error
                hideError();
                
                if (files.length === 0) return;
                
                const file = files[0];
                
                // Validate file type
                if (!file.type.match('image.*')) {
                    showError('Please upload an image file (JPG, PNG, GIF, etc.)');
                    return;
                }
                
                // Validate file size (max 30MB)
                if (file.size > 30 * 1024 * 1024) {
                    showError('File size exceeds 30MB limit. Please upload a smaller file.');
                    return;
                }
                
                // Display file info
                fileName.textContent = file.name;
                selectedFile.style.display = 'block';
                
                // Enable analyze button
                analyzeBtn.disabled = false;
                
                // Store the file for upload
                currentFile = file;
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
                                console.error("Error parsing response:", error);
                                handleError('Failed to parse response. The server returned an invalid response.');
                            }
                        } else {
                            // Error handling
                            try {
                                const errorResponse = JSON.parse(xhr.responseText);
                                handleError(errorResponse.error || errorResponse.detail || 'Processing failed. Please try again.');
                            } catch (error) {
                                console.error("Error handling error response:", error);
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
                    console.error("Error:", message);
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
                                
                                // Safety check for required data
                                if (!data || !data.metadata || !data.metadata.image_type) {
                                    throw new Error("Invalid response data structure");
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
                                    
                                    // Safely handle text content of different types
                                    let formattedText = formatTextContent(data.text.content);
                                    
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
                                    
                                    // Safely process each object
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
                        return text.split('\n').map(line => `<p>${line || ' '}</p>`).join('');
                    }
                    
                    // If it's an array (like blocks of text)
                    if (Array.isArray(text)) {
                        return text.map(block => {
                            if (typeof block === 'string') {
                                return `<p>${block}</p>`;
                            } else if (block && block.text) {
                                return `<p>${block.text}</p>`;
                            }
                            return '';
                        }).join('');
                    }
                    
                    // If it's an object with a text property
                    if (text && typeof text === 'object' && text.text) {
                        return `<p>${text.text}</p>`;
                    }
                    
                    // If it's not a string, just return a placeholder
                    return '<p><em>Content available in structured format</em></p>';
                }
                
                // Reset UI to initial state
                function resetUI() {
                    resultsContainer.style.display = 'none';
                    uploadZone.style.display = 'block';
                    fileInput.value = '';
                    currentFile = null;
                    analyzeBtn.disabled = true;
                    selectedFile.style.display = 'none';
                }
                
                // Start upload
                xhr.send(formData);
            }
        });
    </script>
</body>
</html>
    '''
    
    # Write the new file
    with open('main.py', 'w') as f:
        f.write(before_template + fixed_template + after_template)
    
    print("Successfully updated the HTML template with fixed JavaScript")
else:
    print("Could not find the template section in main.py")
</parameter name="file_text">
<parameter name="old_str">null