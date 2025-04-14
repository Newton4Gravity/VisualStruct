import json
from datetime import datetime
import re
from core.scene_description import generate_scene_description

def log_event(event: str):
    """
    Log an event to the setup_log.json file
    
    Args:
        event (str): The event to log
    """
    try:
        with open("logs/setup_log.json", "r+") as file:
            data = json.load(file)
            data["log"].append({
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "event": event
            })
            file.seek(0)
            json.dump(data, file, indent=2)
            file.truncate()
    except Exception as e:
        print(f"Error logging event: {e}")

def format_response(image_metadata, text_results, object_results):
    """
    Format the combined results into a structured response
    
    Args:
        image_metadata (dict): Metadata about the processed image
        text_results (dict): Results from OCR processing
        object_results (dict): Results from object detection
        
    Returns:
        dict: Combined structured results
    """
    try:
        # Get image type from object detection results
        image_type = object_results.get("image_type", "document")
        
        # Generate summary based on image type
        summary = generate_summary(text_results, object_results, image_type)
        
        # Check for sensitive information (only for documents with text)
        contains_sensitive_info = False
        if image_type == "document" and "text_summary" in text_results:
            contains_sensitive_info = detect_sensitive_info(text_results["text_summary"])
        
        # Determine document/image type
        content_type = "unknown"
        if image_type == "document" and "text_summary" in text_results:
            text_content = text_results.get("text_summary", "")
            objects = object_results.get("detected_objects", [])
            content_type = determine_document_type(text_content, objects)
        else:
            # For non-document types, use the image type
            content_type = image_type
        
        # Combine results
        result = {
            "metadata": {
                "filename": image_metadata.get("filename", ""),
                "format": image_metadata.get("format", ""),
                "width": image_metadata.get("width", 0),
                "height": image_metadata.get("height", 0),
                "processed_at": datetime.utcnow().isoformat() + "Z",
                "document_type": content_type
            },
            "text_content": text_results,
            "visual_content": object_results,
            "summary": summary,
            "warnings": {
                "contains_sensitive_info": contains_sensitive_info
            }
        }
        
        log_event(f"Response formatted successfully for {image_type} type")
        return result
    
    except Exception as e:
        log_event(f"Error formatting response: {str(e)}")
        return {
            "error": f"Error formatting response: {str(e)}",
            "metadata": image_metadata,
            "text_content": text_results,
            "visual_content": object_results
        }

def generate_summary(text_results, object_results, image_type="document"):
    """
    Generate a summary of the analyzed image content
    
    Args:
        text_results (dict): Results from OCR processing
        object_results (dict): Results from object detection
        image_type (str): Type of image (portrait, document, scene)
        
    Returns:
        dict: Summary information
    """
    try:
        # Extract the text summary from OCR results
        text_summary = text_results.get("text_summary", "")
        
        # Get count of detected objects
        object_count = object_results.get("count", 0)
        detected_objects = object_results.get("detected_objects", [])
        
        # Count object types
        object_types = {}
        for obj in detected_objects:
            obj_type = obj.get("type", obj.get("label", "unknown"))
            object_types[obj_type] = object_types.get(obj_type, 0) + 1
        
        # Different summary generation based on image type
        if image_type in ["portrait", "scene"]:
            # For portraits and scenes, use scene description generator
            description = generate_scene_description(image_type, object_results)
            
            # For non-document types, text analysis is less relevant
            is_text_heavy = False
            word_count = 0
            
            # Visual weight depends on object count
            is_visual_heavy = True
        else:
            # For documents, analyze text and visual balance
            text_length = len(text_summary)
            is_text_heavy = text_length > 100
            is_visual_heavy = object_count > 5
            word_count = len(text_summary.split()) if text_summary else 0
            
            # Generate a document description
            if is_text_heavy and is_visual_heavy:
                description = "Mixed document with significant text and visual elements"
            elif is_text_heavy:
                description = "Text-heavy document with minimal visual elements"
            elif is_visual_heavy:
                description = "Visual-heavy document with minimal text"
            else:
                description = "Simple document with limited content"
        
        # Compile the summary
        summary = {
            "description": description,
            "word_count": word_count,
            "object_count": object_count,
            "object_types": object_types,
            "is_text_heavy": is_text_heavy,
            "is_visual_heavy": is_visual_heavy
        }
        
        log_event(f"Summary generated successfully for {image_type}")
        return summary
    
    except Exception as e:
        log_event(f"Error generating summary: {str(e)}")
        return {
            "error": f"Error generating summary: {str(e)}",
            "description": "Unable to generate summary due to an error"
        }

def determine_document_type(text_content, objects):
    """
    Determine the type of document based on content analysis
    
    Args:
        text_content (str): Extracted text from the document
        objects (list): Detected objects in the document
        
    Returns:
        str: Estimated document type
    """
    try:
        # Text patterns for different document types
        patterns = {
            "invoice": r"(invoice|receipt|bill|payment|total|amount|tax|subtotal)",
            "resume": r"(resume|cv|curriculum vitae|work experience|education|skills)",
            "article": r"(article|introduction|conclusion|references|abstract)",
            "form": r"(form|please fill|signature|date of birth|address|phone|email)",
            "letter": r"(dear|sincerely|regards|to whom it may concern)",
            "report": r"(report|findings|analysis|conclusion|results|summary)"
        }
        
        # Check each pattern
        for doc_type, pattern in patterns.items():
            if re.search(pattern, text_content, re.IGNORECASE):
                return doc_type
        
        # If no pattern matches, try to determine based on visual elements
        table_count = sum(1 for obj in objects if obj.get("type") == "rectangle")
        image_count = len(objects)
        
        if table_count > 5:
            return "spreadsheet"
        elif image_count > 10 and len(text_content.split()) < 50:
            return "diagram or illustration"
            
        # Default if no specific type is determined
        return "general document"
    
    except Exception as e:
        log_event(f"Error determining document type: {str(e)}")
        return "unknown"

def detect_sensitive_info(text_content):
    """
    Detect potential sensitive information in the text
    
    Args:
        text_content (str): Extracted text from the document
        
    Returns:
        bool: Whether sensitive information was detected
    """
    try:
        # Skip if empty text
        if not text_content:
            return False
            
        # Patterns for different types of sensitive information
        patterns = {
            "credit_card": r"\b(?:\d[ -]*?){13,16}\b",
            "ssn": r"\b\d{3}[-*]?\d{2}[-*]?\d{4}\b",
            "phone": r"\b(?:\+\d{1,2}\s)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b",
            "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
            "password": r"\b(?:password|passcode|pin|secret)[\s:]+\S+\b"
        }
        
        # Check each pattern
        for sensitive_type, pattern in patterns.items():
            if re.search(pattern, text_content, re.IGNORECASE):
                log_event(f"Detected sensitive information of type: {sensitive_type}")
                return True
                
        return False
    
    except Exception as e:
        log_event(f"Error detecting sensitive information: {str(e)}")
        return False