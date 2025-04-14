import io
import json
from PIL import Image, ImageOps, UnidentifiedImageError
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
        
        # Open the image
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        
        # Auto-rotate based on EXIF data (HD feature)
        image = ImageOps.exif_transpose(image)
        
        # Store original dimensions
        original_width, original_height = image.size
        
        # Resize to max resolution (2048x2048) while maintaining aspect ratio (HD feature)
        image.thumbnail(MAX_RESOLUTION)
        
        # Build metadata
        metadata = {
            "filename": filename,
            "size": file_size,
            "original_width": original_width,
            "original_height": original_height,
            "processed_width": image.width,
            "processed_height": image.height,
            "format": getattr(image, "format", "JPEG"),
            "hd_processed": True,
            "resized": original_width != image.width or original_height != image.height,
            "reduction_ratio": 1.0 if file_size == 0 else (image.width * image.height) / (original_width * original_height)
        }
        
        return image, metadata
        
    except UnidentifiedImageError:
        log_event("Invalid image format uploaded")
        raise ValueError("The file could not be identified as a valid image format")
        
    except Exception as e:
        log_event(f"HD processing error: {str(e)}")
        raise ValueError(f"HD processing failed: {str(e)}")