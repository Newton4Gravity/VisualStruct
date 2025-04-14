import json
import re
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
    Determine if an image is likely a screenshot based on filename and properties
    
    Args:
        filename (str): Original filename of the image
        image (PIL.Image): The loaded PIL image object
        
    Returns:
        tuple: (is_screenshot, source_device)
    """
    try:
        # Check filename for screenshot indicators
        filename_lower = filename.lower()
        screenshot_indicators = [
            "screenshot", "screen", "capture", "shot", "scrn", 
            "screengrab", "screen_", "sc_", "scr_"
        ]
        
        # Common screenshot filename patterns from devices
        is_ios_screenshot = bool(re.search(r"^(img_\d+\.png|screenshot.*\.png)$", filename_lower))
        is_android_screenshot = bool(re.search(r"^screenshot_\d+.*\.jpg$", filename_lower))
        is_windows_screenshot = bool(re.search(r"^screenshot.*\.png$", filename_lower))
        
        # Check filename for screenshot indicators
        has_screenshot_name = any(indicator in filename_lower for indicator in screenshot_indicators)
        
        # Check image aspect ratio - many screenshots have standard device ratios
        width, height = image.size
        aspect_ratio = width / height if height > 0 else 0
        
        # Common device aspect ratios
        mobile_ratios = [9/16, 9/19.5, 9/18, 9/20, 9/21]  # Common mobile aspect ratios
        desktop_ratios = [16/9, 4/3, 16/10, 5/4, 3/2]     # Common desktop aspect ratios
        
        # Check for close match to a common ratio
        is_mobile_ratio = any(abs(aspect_ratio - ratio) < 0.1 for ratio in mobile_ratios)
        is_desktop_ratio = any(abs(aspect_ratio - ratio) < 0.1 for ratio in desktop_ratios)
        
        # Check for UI elements that might indicate a screenshot of VisualStruct itself
        # This would require image analysis which is complex, so we'll rely on filename and ratio
        
        # Determine the likely source
        is_screenshot = (
            is_ios_screenshot or 
            is_android_screenshot or 
            is_windows_screenshot or 
            has_screenshot_name
        )
        
        # If the aspect ratio strongly suggests a device but filename doesn't, still flag it
        if not is_screenshot and (is_mobile_ratio or is_desktop_ratio):
            is_screenshot = True
        
        # Determine the source device
        if is_screenshot:
            if is_ios_screenshot or (is_mobile_ratio and "iphone" in filename_lower):
                source_device = "ios"
            elif is_android_screenshot or (is_mobile_ratio and "android" in filename_lower):
                source_device = "android"
            elif is_windows_screenshot or (is_desktop_ratio and ("win" in filename_lower or "windows" in filename_lower)):
                source_device = "windows"
            elif is_desktop_ratio:
                source_device = "desktop"
            elif is_mobile_ratio:
                source_device = "mobile"
            else:
                source_device = "unknown"
        else:
            source_device = None
        
        if is_screenshot:
            log_event(f"Detected likely screenshot from {source_device} device")
        
        return is_screenshot, source_device
    
    except Exception as e:
        log_event(f"Error in screenshot detection: {str(e)}")
        return False, None