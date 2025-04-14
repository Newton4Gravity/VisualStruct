import io
import json
import base64
from PIL import Image, ImageOps, ImageEnhance, ImageFilter, UnidentifiedImageError
import os
import tempfile
from datetime import datetime

# Constants from the HD version
MAX_RESOLUTION = (2048, 2048)
MAX_SIZE_MB = 30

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

def image_to_base64(img):
    """
    Convert a PIL image to base64 string
    
    Args:
        img (PIL.Image): The image to convert
        
    Returns:
        str: Base64 encoded string of the image
    """
    buffered = io.BytesIO()
    img.save(buffered, format="JPEG", quality=85)
    return base64.b64encode(buffered.getvalue()).decode('utf-8')

def process_image_hd(image_bytes, filename):
    """
    Process an image using the HD features.
    
    Args:
        image_bytes (bytes): The raw image bytes
        filename (str): Original filename
        
    Returns:
        tuple: (PIL.Image, dict) - Processed image and metadata
    """
    try:
        # Check file size - HD Version supports up to 30MB
        file_size = len(image_bytes)
        if file_size > MAX_SIZE_MB * 1024 * 1024:  # 30MB limit for HD version
            log_event(f"Image too large: {file_size / (1024*1024):.2f}MB")
            raise ValueError(f"The file size is {file_size / (1024*1024):.2f}MB. Please upload an image smaller than 30MB.")
        
        # Track image processing stages for the Time Travel feature
        transformation_stages = []
        
        # Stage 1: Original Image
        original_image = Image.open(io.BytesIO(image_bytes))
        # Convert to RGB if needed (for consistent processing)
        if original_image.mode != "RGB":
            original_image = original_image.convert("RGB")
        
        transformation_stages.append({
            "name": "Original Image",
            "description": "The image as originally uploaded",
            "base64": image_to_base64(original_image)
        })
        
        # Stage 2: Auto-rotated Image
        rotated_image = ImageOps.exif_transpose(original_image)
        # Only add this stage if rotation actually happened
        if rotated_image.size != original_image.size or rotated_image.getdata() != original_image.getdata():
            transformation_stages.append({
                "name": "Auto-Rotated",
                "description": "Image rotated based on EXIF orientation",
                "base64": image_to_base64(rotated_image)
            })
        
        # Store original dimensions
        original_width, original_height = rotated_image.size
        
        # Stage 3: Resized Image (if necessary)
        resized_image = rotated_image.copy()
        resized_image.thumbnail(MAX_RESOLUTION)
        
        # Only add this stage if resizing actually happened
        if resized_image.size != rotated_image.size:
            transformation_stages.append({
                "name": "Resized",
                "description": f"Resized to fit within {MAX_RESOLUTION[0]}x{MAX_RESOLUTION[1]} pixels",
                "base64": image_to_base64(resized_image)
            })
        
        # Stage 4: Enhance contrast (optional enhancement for visualization)
        enhanced_image = ImageEnhance.Contrast(resized_image).enhance(1.2)
        
        # Only if there's a visible difference
        if enhanced_image.size == resized_image.size:  # Same size check
            transformation_stages.append({
                "name": "Enhanced",
                "description": "Contrast enhanced for better visibility",
                "base64": image_to_base64(enhanced_image)
            })
        
        # Stage 5: Edge detection (optional enhancement for visualization)
        edge_enhanced = resized_image.filter(ImageFilter.EDGE_ENHANCE)
        transformation_stages.append({
            "name": "Edge Detection",
            "description": "Edges enhanced for structure analysis",
            "base64": image_to_base64(edge_enhanced)
        })
        
        # Build metadata
        metadata = {
            "filename": filename,
            "size": file_size,
            "original_width": original_width,
            "original_height": original_height,
            "processed_width": resized_image.width,
            "processed_height": resized_image.height,
            "format": getattr(original_image, "format", "JPEG"),
            "hd_processed": True,
            "resized": original_width != resized_image.width or original_height != resized_image.height,
            "reduction_ratio": 1.0 if file_size == 0 else (resized_image.width * resized_image.height) / (original_width * original_height),
            "transformation_stages": transformation_stages  # Include transformation stages in metadata
        }
        
        # Return the final processed image and the metadata
        return resized_image, metadata
        
    except UnidentifiedImageError:
        log_event("Invalid image format uploaded")
        raise ValueError("The file could not be identified as a valid image format")
        
    except Exception as e:
        log_event(f"HD processing error: {str(e)}")
        raise ValueError(f"HD processing failed: {str(e)}")