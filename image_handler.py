"""
Image Handler Module for VisualStruct

This module provides functions for handling, resizing, and extracting metadata from images.
"""

import os
import json
import tempfile
from datetime import datetime
from io import BytesIO
from PIL import Image, ExifTags

def resize_image(input_path, output_path, max_size=2048):
    """
    Resize an image to a maximum dimension while preserving aspect ratio
    
    Args:
        input_path (str): Path to the input image
        output_path (str): Path where the resized image will be saved
        max_size (int): Maximum dimension (width or height)
    """
    with Image.open(input_path) as img:
        # Get original size
        width, height = img.size
        
        # Check if resizing is needed
        if width <= max_size and height <= max_size:
            img.save(output_path)
            return
        
        # Calculate new dimensions
        if width > height:
            new_width = max_size
            new_height = int(height * (max_size / width))
        else:
            new_height = max_size
            new_width = int(width * (max_size / height))
        
        # Resize image
        resized_img = img.resize((new_width, new_height), Image.LANCZOS)
        
        # Save resized image
        resized_img.save(output_path)

def is_supported_format(filepath):
    """
    Check if a file has a supported image format
    
    Args:
        filepath (str): Path to the file
        
    Returns:
        bool: True if the file has a supported format, False otherwise
    """
    supported_formats = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp'}
    
    # Check file extension
    ext = os.path.splitext(filepath)[1].lower()
    if ext not in supported_formats:
        return False
    
    # Try to open with PIL to confirm it's a valid image
    try:
        with Image.open(filepath) as img:
            img.verify()
        return True
    except:
        return False

def get_image_metadata(image_path):
    """
    Get metadata from an image file
    
    Args:
        image_path (str): Path to the image file
        
    Returns:
        dict: A dictionary with the image metadata
    """
    metadata = {}
    
    try:
        with Image.open(image_path) as img:
            # Basic metadata
            metadata["format"] = img.format
            metadata["mode"] = img.mode
            metadata["width"], metadata["height"] = img.size
            metadata["aspect_ratio"] = metadata["width"] / metadata["height"]
            
            # File metadata
            metadata["filename"] = os.path.basename(image_path)
            metadata["filesize"] = os.path.getsize(image_path)
            
            # EXIF data if available
            exif_data = {}
            if hasattr(img, '_getexif') and img._getexif():
                for tag, value in img._getexif().items():
                    if tag in ExifTags.TAGS:
                        tag_name = ExifTags.TAGS[tag]
                        # Convert values that aren't JSON serializable
                        if isinstance(value, bytes):
                            value = value.decode('utf-8', 'ignore')
                        exif_data[tag_name] = str(value) if not isinstance(value, (int, float, bool, str, type(None))) else value
                
                metadata["exif"] = exif_data
    except Exception as e:
        metadata["error"] = str(e)
    
    return metadata

def convert_to_jpg(input_path, output_path=None):
    """
    Convert an image file to JPG format
    
    Args:
        input_path (str): Path to the input image
        output_path (str, optional): Path where the JPG image will be saved. If None, a path will be created.
        
    Returns:
        str: Path to the converted image
    """
    if not output_path:
        output_path = os.path.splitext(input_path)[0] + '.jpg'
    
    try:
        with Image.open(input_path) as img:
            # Convert to RGB (required for some formats like RGBA)
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Save as JPG
            img.save(output_path, 'JPEG', quality=95)
            
            return output_path
    except Exception as e:
        raise Exception(f"Failed to convert image to JPG: {str(e)}")

def get_image_from_bytes(image_bytes):
    """
    Load an image from bytes
    
    Args:
        image_bytes (bytes): The image bytes
        
    Returns:
        PIL.Image: The loaded image
    """
    try:
        return Image.open(BytesIO(image_bytes))
    except Exception as e:
        raise Exception(f"Failed to load image from bytes: {str(e)}")

def auto_rotate_image(img):
    """
    Auto-rotate an image based on EXIF orientation
    
    Args:
        img (PIL.Image): The image to rotate
        
    Returns:
        PIL.Image: The rotated image
    """
    try:
        # Check if the image has EXIF data
        if hasattr(img, '_getexif') and img._getexif():
            # Get the EXIF orientation tag
            exif = img._getexif()
            if exif and 274 in exif:  # 274 is the orientation tag
                orientation = exif[274]
                
                # Rotate the image based on the orientation
                if orientation == 2:
                    img = img.transpose(Image.FLIP_LEFT_RIGHT)
                elif orientation == 3:
                    img = img.rotate(180, expand=True)
                elif orientation == 4:
                    img = img.transpose(Image.FLIP_TOP_BOTTOM)
                elif orientation == 5:
                    img = img.transpose(Image.FLIP_LEFT_RIGHT).rotate(90, expand=True)
                elif orientation == 6:
                    img = img.rotate(270, expand=True)
                elif orientation == 7:
                    img = img.transpose(Image.FLIP_LEFT_RIGHT).rotate(270, expand=True)
                elif orientation == 8:
                    img = img.rotate(90, expand=True)
        
        return img
    except Exception as e:
        # If there's an error, return the original image
        return img