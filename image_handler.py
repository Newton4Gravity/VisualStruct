from PIL import Image, ImageOps, ImageDraw
import os
import logging
import tempfile
import gc
import time
import shutil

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

def save_debug_image(img, out_path, label="", metadata=None):
    """
    Save a debug version of the image with annotations for troubleshooting.
    
    Args:
        img (PIL.Image): The image to annotate
        out_path (str): Path to save the debug image
        label (str): Text label to add to the image
        metadata (dict, optional): Additional metadata to display on the image
    
    Returns:
        str: Path to the saved debug image
    """
    try:
        # Create a copy to avoid modifying the original
        debug_img = img.copy()
        draw = ImageDraw.Draw(debug_img)
        
        # Add label at the top
        draw.rectangle(((0, 0), (debug_img.width, 30)), fill=(0, 0, 0, 128))
        draw.text((10, 10), label, fill=(255, 255, 255))
        
        # Add metadata if provided
        if metadata and isinstance(metadata, dict):
            y_pos = 40
            draw.rectangle(((0, 30), (debug_img.width, 30 + 20 * len(metadata))), fill=(0, 0, 0, 100))
            for key, value in metadata.items():
                draw.text((10, y_pos), f"{key}: {value}", fill=(255, 255, 255))
                y_pos += 20
        
        # Save the debug image
        os.makedirs(os.path.dirname(out_path) if os.path.dirname(out_path) else '.', exist_ok=True)
        debug_img.save(out_path)
        logging.info(f"Debug image saved to {out_path}")
        return out_path
    except Exception as e:
        logging.error(f"Error saving debug image: {str(e)}")
        return None

def validate_image(file_path, max_size_mb=20):
    """
    Validates an image file for processing with enhanced error checking.
    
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
            width, height = img.size
            mode = img.mode
            
            # Check for unreasonably large dimensions that might cause memory issues
            if width * height > 100000000:  # More than 100 megapixels
                return False, f"Image dimensions too large ({width}×{height}). Maximum recommended is 10000×10000 pixels."
                
            # Check for unsupported modes
            if mode not in ('RGB', 'RGBA', 'L', 'P'):
                return False, f"Image mode '{mode}' is not fully supported. Please convert to RGB or RGBA."
                
        return True, None
    except Exception as e:
        logging.error(f"Image validation failed: {str(e)}")
        return False, f"Invalid image file: {str(e)}"

def process_large_image(input_path, temp_dir=None, max_size=2048):
    """
    Process large images with memory-efficient handling to prevent crashes.
    Uses a staged approach with incremental processing for very large images.
    
    Args:
        input_path (str): Path to the input image file
        temp_dir (str, optional): Directory to store temporary files
        max_size (int): Maximum dimensions (width or height) for processing
        
    Returns:
        tuple: (success, result_or_error_message)
            - If successful: (True, processed_image_path)
            - If failed: (False, error_message)
    """
    # Use system temp directory if none specified
    if temp_dir is None:
        temp_dir = "temp/uploads"
    
    os.makedirs(temp_dir, exist_ok=True)
    
    # Generate unique temporary file names
    unique_id = str(int(time.time() * 1000))
    base_name = os.path.basename(input_path)
    temp_file = os.path.join(temp_dir, f"resized_{unique_id}_{base_name}")
    
    try:
        # Process in blocks to avoid memory issues
        start_time = time.time()
        logging.info(f"Starting large image processing: {input_path}")
        
        # Check file size
        file_size_mb = os.path.getsize(input_path) / (1024 * 1024)
        
        # Try to get basic metadata without loading the whole image
        try:
            with Image.open(input_path) as img:
                original_width, original_height = img.size
                original_format = img.format or "JPEG"
                original_mode = img.mode
                logging.info(f"Image size: {original_width}x{original_height}, Format: {original_format}, Mode: {original_mode}")
                
                # If image is very large, use a more aggressive approach
                if file_size_mb > 10 or (original_width > 5000 and original_height > 5000):
                    logging.info(f"Large image detected ({file_size_mb:.2f}MB), using staged processing")
                    
                    # Use a special approach for extremely large images
                    # First resize to an intermediate size to avoid memory errors
                    intermediate_size = min(4000, max(original_width, original_height))
                    intermediate_file = os.path.join(temp_dir, f"intermediate_{unique_id}_{base_name}")
                    
                    # Create a thumbnail with a smaller resolution first
                    img.thumbnail((intermediate_size, intermediate_size))
                    img.save(intermediate_file)
                    
                    # Force garbage collection after first resize
                    img = None
                    gc.collect()
                    
                    # Now load the intermediate image and resize to final size
                    with Image.open(intermediate_file) as intermediate_img:
                        intermediate_img.thumbnail((max_size, max_size))
                        intermediate_img.save(temp_file)
                    
                    # Remove the intermediate file
                    try:
                        os.remove(intermediate_file)
                    except:
                        pass
                        
                else:
                    # For smaller images, resize directly
                    resize_image(input_path, temp_file, max_size)
        except Exception as img_error:
            # If metadata extraction fails, try direct resize
            logging.warning(f"Metadata extraction failed: {str(img_error)}, trying direct resize")
            resize_image(input_path, temp_file, max_size)
        
        # Verify the resized file exists and is valid
        if not os.path.exists(temp_file) or os.path.getsize(temp_file) == 0:
            return False, "Resized image file is missing or empty"
            
        # Verify we can open the resized image
        try:
            with Image.open(temp_file) as test_img:
                test_img.verify()
        except Exception as verify_error:
            return False, f"Resized image verification failed: {str(verify_error)}"
        
        # Force garbage collection to free memory
        gc.collect()
        
        processing_time = time.time() - start_time
        logging.info(f"Image processed successfully in {processing_time:.2f}s: {temp_file}")
        
        return True, temp_file
    except Exception as e:
        error_msg = f"Failed to process large image: {str(e)}"
        logging.error(error_msg)
        # Try to clean up temp files
        try:
            if os.path.exists(temp_file):
                os.remove(temp_file)
        except Exception as cleanup_error:
            logging.warning(f"Failed to clean up temp file: {str(cleanup_error)}")
        return False, error_msg

def cleanup_image_files(file_paths, delay=0):
    """
    Clean up temporary image files safely.
    
    Args:
        file_paths (list): List of file paths to clean up
        delay (int): Optional delay in seconds before deletion
    """
    if delay > 0:
        time.sleep(delay)
        
    for file_path in file_paths:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                logging.debug(f"Cleaned up temp file: {file_path}")
        except Exception as e:
            logging.warning(f"Failed to clean up {file_path}: {str(e)}")

def check_image_corruption(image_path):
    """
    Performs extended checks to detect image corruption.
    
    Args:
        image_path (str): Path to the image file
        
    Returns:
        tuple: (is_corrupt, reason)
    """
    try:
        # First check if the file exists and is not empty
        if not os.path.exists(image_path):
            return True, "File does not exist"
            
        file_size = os.path.getsize(image_path)
        if file_size == 0:
            return True, "File is empty (0 bytes)"
            
        with Image.open(image_path) as img:
            # Try to load the full image data to check for corruption
            img.load()
            
            # Check for unusual image characteristics
            width, height = img.size
            
            # Avoid division by zero
            if height <= 0:
                return True, f"Invalid height: {height}"
                
            aspect_ratio = width / height
            
            # Check for suspicious aspect ratios (extremely wide or tall)
            if aspect_ratio > 20 or aspect_ratio < 0.05:
                return True, f"Unusual aspect ratio: {aspect_ratio:.2f}"
                
            # Check for suspicious sizes
            if width < 10 or height < 10:
                return True, f"Image too small: {width}x{height}"
            
            # Check for excessively large dimensions
            if width > 20000 or height > 20000:
                return True, f"Image dimensions too large: {width}x{height}"
                
            # Check for valid bands
            if hasattr(img, 'getbands'):
                bands = img.getbands()
                if not bands:
                    return True, "No image bands detected"
            
            # Check for valid mode
            if img.mode not in ('RGB', 'RGBA', 'L', 'P', '1'):
                return True, f"Unsupported image mode: {img.mode}"
            
            # If we got this far, the image seems valid
            return False, None
    except Exception as e:
        logging.error(f"Image corruption check failed: {str(e)}")
        return True, f"Image corruption detected: {str(e)}"