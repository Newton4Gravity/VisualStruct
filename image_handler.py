from PIL import Image
import imageio
import os

def resize_image(input_path, output_path, max_size=2048):
    """
    Resize an image to a maximum dimension while preserving aspect ratio
    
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
    Check if a file has a supported image format
    
    Args:
        filepath (str): Path to the file
        
    Returns:
        bool: True if the file has a supported format, False otherwise
    """
    return filepath.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp'))

def get_image_metadata(image_path):
    """
    Get metadata from an image file
    
    Args:
        image_path (str): Path to the image file
        
    Returns:
        dict: A dictionary with the image metadata
    """
    with Image.open(image_path) as img:
        return {
            "width": img.width,
            "height": img.height,
            "format": img.format,
            "mode": img.mode,
            "aspect_ratio": img.width / img.height,
            "orientation": "portrait" if img.height > img.width else "landscape"
        }