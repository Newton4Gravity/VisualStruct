from flask import Flask, request, jsonify, render_template, Response, send_from_directory
import io
import json
from PIL import Image, ImageOps, UnidentifiedImageError
import os
import traceback
from datetime import datetime
import tempfile
import uuid
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('VisualStruct')

# Import the HD processor module
from core.hd_processor import process_image_hd, MAX_SIZE_MB, MAX_RESOLUTION
from core.ocr import perform_ocr
from core.vision import detect_objects
from core.formatter import format_response
from core.classifier import classify_image
from core.screenshot_detector import is_likely_screenshot

# Import simple error logging module
from simple_error_logger import log_error

app = Flask(__name__)

# Create directories for storing saved analyses and images
SAVED_ANALYSES_DIR = "saved_analyses"
SAVED_IMAGES_DIR = "saved_images"
LOGS_DIR = "logs"
os.makedirs(SAVED_ANALYSES_DIR, exist_ok=True)
os.makedirs(SAVED_IMAGES_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

# Import the DALL-E Prompt Generator app
import dalle_prompt_api
# Register the Blueprint with a URL prefix
app.register_blueprint(dalle_prompt_api.app, url_prefix='/dalle')

# Add a simple error handler for the application
@app.errorhandler(500)
def handle_500_error(e):
    log_error(e, context={'type': '500_error'})
    return jsonify({"error": "Server error", "message": str(e)}), 500

# Add a 404 error handler
@app.errorhandler(404)
def handle_404_error(e):
    log_error(e, context={'type': '404_error'})
    return jsonify({"error": "Not found", "message": str(e)}), 404

# Serve static files
@app.route('/static/<path:filename>')
def serve_static(filename):
    return send_from_directory('static', filename)

@app.route('/')
def index():
    return render_template('landing.html')

@app.route('/app')
def app_index():
    return render_template('index.html')
    
@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')
    
@app.route('/dev')
def dev_portal():
    """Simple developer portal"""
    return render_template('dev_portal.html')
    
@app.route('/internal/error-logs')
def view_error_logs():
    """Internal page to view error logs - not shown in navigation"""
    return render_template('error_logs.html')
    
@app.route('/api/error-logs')
def get_error_logs():
    """API endpoint to get error logs as JSON"""
    from simple_error_logger import get_errors
    errors = get_errors(limit=100)
    return jsonify(errors)
    
@app.route('/clear-error-logs', methods=['POST'])
def clear_error_logs():
    """Clear all error logs"""
    from simple_error_logger import clear_errors
    success = clear_errors()
    if success:
        return jsonify({"success": True, "message": "Error logs cleared successfully"})
    else:
        return jsonify({"success": False, "error": "Failed to clear error logs"}), 500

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
                
                # Add a unique ID to the data for potential saving
                analysis_id = str(uuid.uuid4())
                structured_data["analysis_id"] = analysis_id
                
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
        logger.error(f"Upload error: {str(e)}")
        log_error(e, context={'route': '/upload/', 'action': 'handle_upload'})
        return jsonify({
            "error": "Upload failed",
            "detail": str(e)
        }), 500


@app.route('/save-analysis', methods=['POST'])
def save_analysis():
    """Save analysis results to a JSON file in the saved_analyses directory"""
    try:
        data = request.json
        
        if not data:
            return jsonify({"error": "No data provided"}), 400
            
        # Ensure we have an analysis ID
        analysis_id = data.get('analysis_id')
        if not analysis_id:
            analysis_id = str(uuid.uuid4())
            data['analysis_id'] = analysis_id
            
        # Add timestamp
        data['saved_at'] = datetime.now().isoformat()
        
        # Save to file
        file_path = os.path.join(SAVED_ANALYSES_DIR, f"{analysis_id}.json")
        with open(file_path, 'w') as f:
            json.dump(data, f, indent=2)
            
        return jsonify({
            "success": True,
            "message": "Analysis saved successfully",
            "analysis_id": analysis_id
        })
        
    except Exception as e:
        logger.error(f"Error saving analysis: {str(e)}")
        log_error(e, context={'route': '/save-analysis', 'action': 'save_analysis'})
        return jsonify({"error": "Failed to save analysis", "detail": str(e)}), 500


@app.route('/save-image', methods=['POST'])
def save_image():
    """Save the image that was analyzed"""
    try:
        if 'file' not in request.files:
            return jsonify({"error": "No file part"}), 400
            
        file = request.files['file']
        analysis_id = request.form.get('analysis_id')
        
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
            
        if not analysis_id:
            return jsonify({"error": "No analysis ID provided"}), 400
            
        # Save the image
        file_path = os.path.join(SAVED_IMAGES_DIR, f"{analysis_id}_{file.filename}")
        file.save(file_path)
        
        return jsonify({
            "success": True,
            "message": "Image saved successfully",
            "file_path": file_path
        })
        
    except Exception as e:
        logger.error(f"Error saving image: {str(e)}")
        log_error(e, context={'route': '/save-image', 'action': 'save_image'})
        return jsonify({"error": "Failed to save image", "detail": str(e)}), 500


@app.route('/get-analyses', methods=['GET'])
def get_analyses():
    """Get a list of all saved analyses"""
    try:
        analyses = []
        
        for filename in os.listdir(SAVED_ANALYSES_DIR):
            if filename.endswith('.json'):
                file_path = os.path.join(SAVED_ANALYSES_DIR, filename)
                with open(file_path, 'r') as f:
                    analysis = json.load(f)
                    # Extract key metadata for the list view
                    analyses.append({
                        "analysis_id": analysis.get("analysis_id"),
                        "filename": analysis.get("metadata", {}).get("filename"),
                        "document_type": analysis.get("metadata", {}).get("document_type"),
                        "saved_at": analysis.get("saved_at"),
                        "word_count": analysis.get("summary", {}).get("word_count", 0),
                        "object_count": analysis.get("summary", {}).get("object_count", 0)
                    })
        
        # Sort by saved_at in descending order (newest first)
        analyses.sort(key=lambda x: x.get("saved_at", ""), reverse=True)
        
        return jsonify(analyses)
        
    except Exception as e:
        logger.error(f"Error retrieving analyses: {str(e)}")
        log_error(e, context={'route': '/get-analyses', 'action': 'get_analyses'})
        return jsonify({"error": "Failed to retrieve analyses", "detail": str(e)}), 500


@app.route('/get-analysis/<analysis_id>', methods=['GET'])
def get_analysis(analysis_id):
    """Get a specific saved analysis"""
    try:
        file_path = os.path.join(SAVED_ANALYSES_DIR, f"{analysis_id}.json")
        
        if not os.path.exists(file_path):
            return jsonify({"error": "Analysis not found"}), 404
            
        with open(file_path, 'r') as f:
            analysis = json.load(f)
            
        return jsonify(analysis)
        
    except Exception as e:
        logger.error(f"Error retrieving analysis: {str(e)}")
        log_error(e, context={'route': '/get-analysis', 'analysis_id': analysis_id})
        return jsonify({"error": "Failed to retrieve analysis", "detail": str(e)}), 500


@app.route('/export-analysis/<analysis_id>/<format>', methods=['GET'])
def export_analysis(analysis_id, format):
    """Export analysis in different formats (json, xml, text)"""
    try:
        file_path = os.path.join(SAVED_ANALYSES_DIR, f"{analysis_id}.json")
        
        if not os.path.exists(file_path):
            return jsonify({"error": "Analysis not found"}), 404
            
        with open(file_path, 'r') as f:
            analysis = json.load(f)
        
        if format == 'json':
            # Return the JSON file for download
            return Response(
                json.dumps(analysis, indent=2),
                mimetype='application/json',
                headers={
                    'Content-Disposition': f'attachment;filename={analysis_id}.json'
                }
            )
            
        elif format == 'xml':
            # Basic conversion to XML format (simplified)
            xml_content = '<?xml version="1.0" encoding="UTF-8"?>\n'
            xml_content += '<analysis>\n'
            
            # Add metadata
            xml_content += '  <metadata>\n'
            for key, value in analysis.get('metadata', {}).items():
                xml_content += f'    <{key}>{value}</{key}>\n'
            xml_content += '  </metadata>\n'
            
            # Add summary
            xml_content += '  <summary>\n'
            for key, value in analysis.get('summary', {}).items():
                xml_content += f'    <{key}>{value}</{key}>\n'
            xml_content += '  </summary>\n'
            
            # Add text content
            xml_content += '  <text_content>\n'
            for text_block in analysis.get('text_content', {}).get('detected_text', []):
                xml_content += '    <text_block>\n'
                xml_content += f'      <text>{text_block.get("text")}</text>\n'
                xml_content += f'      <confidence>{text_block.get("confidence")}</confidence>\n'
                xml_content += '    </text_block>\n'
            xml_content += '  </text_content>\n'
            
            # Add visual content
            xml_content += '  <visual_content>\n'
            for obj in analysis.get('visual_content', {}).get('detected_objects', []):
                xml_content += '    <object>\n'
                xml_content += f'      <name>{obj.get("name")}</name>\n'
                xml_content += f'      <confidence>{obj.get("confidence")}</confidence>\n'
                xml_content += '    </object>\n'
            xml_content += '  </visual_content>\n'
            
            xml_content += '</analysis>'
            
            return Response(
                xml_content,
                mimetype='application/xml',
                headers={
                    'Content-Disposition': f'attachment;filename={analysis_id}.xml'
                }
            )
            
        elif format == 'text':
            # Convert to plain text format
            text_content = f"Analysis ID: {analysis_id}\n\n"
            
            # Add metadata
            text_content += "METADATA\n"
            text_content += "========\n"
            for key, value in analysis.get('metadata', {}).items():
                text_content += f"{key}: {value}\n"
            text_content += "\n"
            
            # Add summary
            text_content += "SUMMARY\n"
            text_content += "=======\n"
            for key, value in analysis.get('summary', {}).items():
                text_content += f"{key}: {value}\n"
            text_content += "\n"
            
            # Add text content
            text_content += "TEXT CONTENT\n"
            text_content += "============\n"
            for i, text_block in enumerate(analysis.get('text_content', {}).get('detected_text', []), 1):
                text_content += f"{i}. {text_block.get('text')} (Confidence: {text_block.get('confidence')})\n"
            text_content += "\n"
            
            # Add visual content
            text_content += "VISUAL CONTENT\n"
            text_content += "==============\n"
            for i, obj in enumerate(analysis.get('visual_content', {}).get('detected_objects', []), 1):
                text_content += f"{i}. {obj.get('name')} (Confidence: {obj.get('confidence')})\n"
            
            return Response(
                text_content,
                mimetype='text/plain',
                headers={
                    'Content-Disposition': f'attachment;filename={analysis_id}.txt'
                }
            )
            
        else:
            return jsonify({"error": "Unsupported export format"}), 400
            
    except Exception as e:
        logger.error(f"Error exporting analysis: {str(e)}")
        log_error(e, context={'route': '/export-analysis', 'analysis_id': analysis_id, 'format': format})
        return jsonify({"error": "Failed to export analysis", "detail": str(e)}), 500
