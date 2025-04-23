from fastapi import APIRouter, File, UploadFile
from fastapi.responses import JSONResponse
from PIL import Image, ImageOps
import io
import logging
import time
from core.fallback import generate_fallback_output, should_use_fallback

router = APIRouter()

MAX_RESOLUTION = (2048, 2048)
MAX_SIZE_MB = 30

def extract_text(image):
    # Placeholder
    return {"detected_text": [], "text_summary": ""}

def detect_objects(image):
    # Placeholder
    return {"detected_objects": [], "count": 0, "image_type": "scene"}

def format_output(image, text_data, object_data, filename="unknown.jpg"):
    """
    Format the output data including handling fallback scenarios
    
    Args:
        image (Image): The PIL Image object
        text_data (dict): Results from text extraction
        object_data (dict): Results from object detection
        filename (str): Original filename
        
    Returns:
        dict: Structured output with fallback support
    """
    # Build base response
    response = {
        "metadata": {
            "filename": filename,
            "format": image.format or "JPEG",
            "mode": image.mode,
            "height": image.height,
            "width": image.width,
            "original_width": getattr(image, "original_width", image.width),
            "original_height": getattr(image, "original_height", image.height),
            "resize_ratio": getattr(image, "resize_ratio", 1.0)
        },
        "summary": {
            "description": "Enhanced image analysis",
            "is_text_heavy": bool(text_data.get("detected_text", [])),
            "is_visual_heavy": bool(object_data.get("count", 0) > 0),
            "word_count": len(text_data.get("detected_text", [])),
            "object_count": object_data.get("count", 0)
        },
        "text_content": text_data,
        "visual_content": object_data,
    }
    
    # Check if we need to use fallback
    fallback_applied = False
    if should_use_fallback(text_data, object_data):
        logging.info(f"Using fallback mechanism for {filename}")
        fallback_data = generate_fallback_output(response)
        if fallback_data:
            response["fallback"] = fallback_data
            fallback_applied = True
            
            # Update summary with fallback info
            response["summary"]["description"] = "Limited analysis - fallback mode activated"
            response["summary"]["fallback_mode"] = True
            response["summary"]["fallback_reason"] = fallback_data["reason"]
            
            # Add the image generation prompt to the top level for easier access
            response["suggested_prompt"] = fallback_data.get("suggested_prompt", 
                "Create a minimalist abstract image with subtle textures.")
            
            # Add a flag to indicate fallback was used (for UI handling)
            response["fallback_used"] = True
    
    # Add diagnostic information about processing outcome
    response["processing_info"] = {
        "timestamp": time.time(),
        "fallback_applied": fallback_applied,
        "text_extraction_success": bool(text_data.get("detected_text", [])),
        "object_detection_success": bool(object_data.get("count", 0) > 0),
        "image_type": object_data.get("image_type", "unknown")
    }
    
    return response

@router.post("/upload/")
async def upload(file: UploadFile = File(...)):
    try:
        image_bytes = await file.read()

        if len(image_bytes) > MAX_SIZE_MB * 1024 * 1024:
            return JSONResponse(
                status_code=413,
                content={"error": f"File exceeds max size of {MAX_SIZE_MB}MB"}
            )

        # Extract the original file name
        filename = file.filename or "unknown.jpg"
        
        # Open and process the image
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        image = ImageOps.exif_transpose(image)
        
        # Save original dimensions before resizing
        original_width, original_height = image.width, image.height
        
        # Resize the image
        image.thumbnail(MAX_RESOLUTION)
        
        # Calculate resize ratio
        resize_ratio = min(image.width / original_width, image.height / original_height) if original_width and original_height else 1.0
        
        # Add original dimensions as attributes for the fallback mechanism
        image.original_width = original_width
        image.original_height = original_height
        image.resize_ratio = resize_ratio

        # Process the image
        text_data = extract_text(image)
        object_data = detect_objects(image)
        
        # Format the output with fallback support
        structured = format_output(image, text_data, object_data, filename=filename)

        return JSONResponse(content=structured)

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": "Processing failed", "detail": str(e)}
        )
