from PIL import Image
import os

def resize_image(input_path, output_path, max_size=2048):
    """
    Resize an image while maintaining aspect ratio
    
    Args:
        input_path (str): Path to the input image
        output_path (str): Path where the resized image will be saved
        max_size (int): Maximum dimension (width or height)
    """
    with Image.open(input_path) as img:
        img.thumbnail((max_size, max_size))
        img.save(output_path)

def is_supported_format(filepath):
    """
    Check if the file is in a supported image format
    
    Args:
        filepath (str): Path to the image file
        
    Returns:
        bool: True if supported, False otherwise
    """
    return filepath.lower().endswith(('.png', '.jpg', '.jpeg', '.webp'))

def get_image_metadata(image_path):
    """
    Extract metadata from an image
    
    Args:
        image_path (str): Path to the image file
        
    Returns:
        dict: Metadata including width, height, format, mode
    """
    with Image.open(image_path) as img:
        return {
            "width": img.width,
            "height": img.height,
            "format": img.format,
            "mode": img.mode,
        }