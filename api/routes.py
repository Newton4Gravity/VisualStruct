from fastapi import APIRouter, File, UploadFile
from fastapi.responses import JSONResponse
from PIL import Image, ImageOps
import io
import os
import tempfile
import logging
from core.ocr import perform_ocr
from core.vision import detect_objects as vision_detect_objects
from core.classifier import classify_image

# Configure logging
logging.basicConfig(level=logging.INFO, 
                  format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('api_routes')

router = APIRouter()

MAX_RESOLUTION = (2048, 2048)
MAX_SIZE_MB = 30

def extract_text(image):
    """
    Extract text from an image using OCR with CoreML integration
    
    Args:
        image (PIL.Image): The loaded PIL Image object
        
    Returns:
        dict: OCR results with text and positions
    """
    try:
        # Save image to a temporary file
        with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as temp_file:
            temp_path = temp_file.name
            image.save(temp_path, format='JPEG')
        
        # Perform OCR (using CoreML if available, falling back to pytesseract)
        ocr_result = perform_ocr(temp_path, is_screenshot=False)
        
        # Clean up
        os.unlink(temp_path)
        
        return ocr_result
    except Exception as e:
        logger.error(f"Text extraction error: {str(e)}")
        return {"detected_text": [], "text_summary": "", "error": str(e)}

def detect_objects(image):
    """
    Detect objects in an image using CoreML-enhanced vision
    
    Args:
        image (PIL.Image): The loaded PIL Image object
        
    Returns:
        dict: Detected objects with their positions and confidence scores
    """
    try:
        # Save image to a temporary file
        with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as temp_file:
            temp_path = temp_file.name
            image.save(temp_path, format='JPEG')
        
        # Get image type through classification
        image_type = classify_image(temp_path).get("image_type", "unknown")
        
        # Detect objects (using CoreML if available, falling back to OpenCV)
        result = vision_detect_objects(temp_path, image_type=image_type)
        
        # Clean up
        os.unlink(temp_path)
        
        return result
    except Exception as e:
        logger.error(f"Object detection error: {str(e)}")
        return {"detected_objects": [], "count": 0, "image_type": "unknown", "error": str(e)}

def format_output(image, text_data, object_data):
    """
    Format the combined results into a structured response
    
    Args:
        image (PIL.Image): The processed PIL Image object
        text_data (dict): Results from OCR processing
        object_data (dict): Results from object detection
        
    Returns:
        dict: Combined structured results formatted for the API response
    """
    # Determine image type from object detection results
    image_type = object_data.get("image_type", "unknown")
    
    # Determine if document contains sensitive information (simplified)
    has_sensitive_info = False
    if "text_summary" in text_data:
        text_summary = text_data["text_summary"].lower()
        sensitive_keywords = ["password", "credit card", "ssn", "social security", 
                             "account number", "secret", "confidential"]
        has_sensitive_info = any(keyword in text_summary for keyword in sensitive_keywords)
    
    # Create document description based on type and content
    if image_type == "document":
        description = "Document containing text"
        # Try to determine document type based on content
        if "invoice" in text_data.get("text_summary", "").lower():
            document_type = "Invoice/Receipt"
        elif "license" in text_data.get("text_summary", "").lower():
            document_type = "License/ID"
        elif "certificate" in text_data.get("text_summary", "").lower():
            document_type = "Certificate"
        else:
            document_type = "General Document"
    elif image_type == "portrait":
        description = "Portrait image with person"
        document_type = "Portrait/ID Photo"
    elif image_type == "scene":
        object_count = object_data.get("count", 0)
        description = f"Scene image with {object_count} detected elements"
        document_type = "Photograph/Scene"
    else:
        description = "Unclassified image content"
        document_type = "Unknown"
    
    # Count number of text regions
    text_region_count = len(text_data.get("detected_text", []))
    
    # Determine if image is text-heavy or visual-heavy
    is_text_heavy = text_region_count > 5
    is_visual_heavy = object_data.get("count", 0) > 3
    
    # Build the response
    return {
        "metadata": {
            "filename": "uploaded_image.jpg",  # Default filename
            "format": "JPEG",
            "height": image.height,
            "width": image.width,
            "size": image.height * image.width * 3,  # Approximate size in bytes
            "processed_size": image.height * image.width * 3,  # Approximate processed size
            "image_type": image_type,
        },
        "document_type": document_type,
        "summary": {
            "description": description,
            "is_text_heavy": is_text_heavy,
            "is_visual_heavy": is_visual_heavy,
            "text_regions": text_region_count,
            "object_count": object_data.get("count", 0),
            "contains_sensitive_info": has_sensitive_info,
        },
        "text": {
            "blocks": text_data.get("detected_text", []),
            "content": text_data.get("text_summary", "")
        },
        "objects": {
            "items": object_data.get("detected_objects", []),
            "count": object_data.get("count", 0)
        }
    }

@router.post("/upload/")
async def upload(file: UploadFile = File(...)):
    try:
        image_bytes = await file.read()

        if len(image_bytes) > MAX_SIZE_MB * 1024 * 1024:
            return JSONResponse(
                status_code=413,
                content={"error": f"File exceeds max size of {MAX_SIZE_MB}MB"}
            )

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        image = ImageOps.exif_transpose(image)
        image.thumbnail(MAX_RESOLUTION)

        text_data = extract_text(image)
        object_data = detect_objects(image)
        structured = format_output(image, text_data, object_data)

        return JSONResponse(content=structured)

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": "Processing failed", "detail": str(e)}
        )
