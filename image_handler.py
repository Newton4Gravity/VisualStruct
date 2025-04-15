from PIL import Image, ImageOps
import os

def resize_image(input_path, output_path=None, max_size=2048):
    """
    Resizes image while maintaining aspect ratio.
    
    Args:
        input_path (str): Path to the input image file
        output_path (str, optional): Path to save the resized image. If None, returns the image object
        max_size (int): Maximum dimensions (width or height) for the resized image
        
    Returns:
        Image or None: If output_path is None, returns the resized PIL Image object;
                      otherwise saves the image and returns None
    """
    with Image.open(input_path) as img:
        # Auto-rotate image based on EXIF data
        img = ImageOps.exif_transpose(img)
        
        # Convert to RGB to ensure compatibility
        if img.mode not in ('RGB', 'RGBA'):
            img = img.convert('RGB')
            
        # Get original dimensions
        original_width, original_height = img.size
        
        # Resize while maintaining aspect ratio
        img.thumbnail((max_size, max_size))
        
        if output_path:
            # Ensure directory exists
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            img.save(output_path)
            return None
        else:
            return img

def is_supported_format(filepath):
    """
    Checks if the file has a supported image format extension.
    
    Args:
        filepath (str): Path to the image file
        
    Returns:
        bool: True if the file format is supported, False otherwise
    """
    return filepath.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.tiff', '.bmp', '.gif'))

def get_image_metadata(image_path):
    """
    Returns image properties like size and format.
    
    Args:
        image_path (str): Path to the image file
        
    Returns:
        dict: Dictionary containing image metadata
    """
    with Image.open(image_path) as img:
        file_size = os.path.getsize(image_path)
        return {
            "width": img.width,
            "height": img.height,
            "format": img.format,
            "mode": img.mode,
            "file_size": file_size,
            "file_size_mb": round(file_size / (1024 * 1024), 2)
        }

def validate_image(file_path, max_size_mb=30):
    """
    Validates an image file for processing.
    
    Args:
        file_path (str): Path to the image file
        max_size_mb (int): Maximum allowed file size in MB
        
    Returns:
        tuple: (is_valid, error_message)
    """
    # Check if file exists
    if not os.path.exists(file_path):
        return False, "File does not exist"
    
    # Check file size
    file_size = os.path.getsize(file_path)
    file_size_mb = file_size / (1024 * 1024)
    
    if file_size_mb > max_size_mb:
        return False, f"File exceeds maximum size of {max_size_mb}MB (Your file: {file_size_mb:.2f}MB)"
    
    # Check if it's a valid image
    try:
        with Image.open(file_path) as img:
            # Try accessing some properties to verify the image is valid
            img.size
            img.mode
        return True, None
    except Exception as e:
        return False, f"Invalid image file: {str(e)}"