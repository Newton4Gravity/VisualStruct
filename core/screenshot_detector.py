import re
import json
from datetime import datetime
from PIL import Image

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

def is_likely_screenshot(filename, image):
    """
    Detect if an image is likely a screenshot based on various heuristics
    
    Args:
        filename (str): Filename of the image
        image (PIL.Image): The loaded PIL Image object
        
    Returns:
        tuple: (is_screenshot, source_device) - Boolean indicating if it's a screenshot and the likely source device
    """
    try:
        # 1. Check for common screenshot filename patterns
        filename_patterns = {
            'ios': [r'screenshot', r'screen.*shot', r'ios_screenshot', r'image\d+'],
            'android': [r'screenshot_\d+', r'screen_\d+', r'android_screenshot'],
            'windows': [r'screenshot.*\d+', r'capture.*\d+', r'snip'],
            'macos': [r'screen.*shot.*\d+', r'capture.*\d+']
        }
        
        lower_filename = filename.lower()
        found_pattern = False
        device_type = 'unknown'
        
        for device, patterns in filename_patterns.items():
            if any(re.search(pattern, lower_filename) for pattern in patterns):
                found_pattern = True
                device_type = device
                break
        
        # 2. Check for common screenshot dimensions
        width, height = image.size
        aspect_ratio = width / height if height > 0 else 0
        
        # Common mobile screen resolutions and aspect ratios
        common_mobile_aspects = [
            (9/16),  # Common mobile aspect (portrait) - 9:16
            (9/19.5),  # iPhone X and newer (portrait)
            (9/19),  # Some Android phones
            (3/4),   # Older mobile devices
        ]
        
        common_desktop_aspects = [
            (16/9),  # Widescreen
            (16/10), # Older widescreen
            (4/3),   # Standard display
            (5/4),   # Some desktop monitors
        ]
        
        # Check for aspect ratio match
        aspect_match = False
        mobile_match = False
        
        # Allow for slight variations in aspect ratio
        for mobile_aspect in common_mobile_aspects:
            if abs(aspect_ratio - mobile_aspect) < 0.1:
                aspect_match = True
                mobile_match = True
                if device_type == 'unknown':
                    device_type = 'mobile'
                break
                
        if not aspect_match:
            for desktop_aspect in common_desktop_aspects:
                if abs(aspect_ratio - desktop_aspect) < 0.1:
                    aspect_match = True
                    if device_type == 'unknown':
                        device_type = 'desktop'
                    break
        
        # 3. Image content analysis for status bars, system UI elements, etc.
        # This is simplified - in a production system you'd use more sophisticated ML approach
        # Just check for a status bar at the top of mobile screenshots
        
        # Extract the top 5% of the image
        top_region_height = int(height * 0.05)
        if top_region_height > 0:
            top_region = image.crop((0, 0, width, top_region_height))
            
            # Convert to grayscale for analysis
            top_region_gray = top_region.convert('L')
            
            # Analyze for status bar characteristics
            # This is a very simplified check - just looking for horizontal uniformity
            pixels = list(top_region_gray.getdata())
            rows = [pixels[i:i+width] for i in range(0, len(pixels), width)]
            
            # Check for horizontal uniformity in the top rows
            row_uniformity = []
            for row in rows:
                if len(row) > 2:  # Ensure row has enough pixels
                    # Calculate standard deviation as a measure of uniformity
                    mean = sum(row) / len(row)
                    variance = sum((x - mean) ** 2 for x in row) / len(row)
                    std_dev = variance ** 0.5
                    row_uniformity.append(std_dev < 30)  # Low std dev = uniform
            
            # Initialize with a default value
            has_uniform_top = False
            
            # Calculate uniformity if we have data
            if row_uniformity:
                has_uniform_top = sum(row_uniformity) / len(row_uniformity) > 0.7
            
            if has_uniform_top and mobile_match:
                # Increased likelihood it's a mobile screenshot
                found_pattern = True
                if device_type == 'unknown':
                    device_type = 'mobile'
        
        # Combine evidence
        is_screenshot = found_pattern or (aspect_match and has_uniform_top)
        
        return is_screenshot, device_type
        
    except Exception as e:
        log_event(f"Screenshot detection error: {str(e)}")
        return False, 'unknown'