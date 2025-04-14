import cv2
import numpy as np
import os
import tempfile
import json
from datetime import datetime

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

def detect_objects(image_path):
    """
    Perform object detection on an image using OpenCV and pretrained models
    
    Args:
        image_path (str): Path to the image file
        
    Returns:
        dict: Detected objects with their positions and confidence scores
    """
    try:
        # Load image
        image = cv2.imread(image_path)
        if image is None:
            log_event(f"Failed to load image for object detection: {image_path}")
            return {"error": "Failed to load image"}
        
        # Get image dimensions
        height, width = image.shape[:2]
        
        # For now, implement a basic object detection approach
        # using edge detection and contour analysis
        
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Apply Gaussian blur to reduce noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Detect edges
        edges = cv2.Canny(blurred, 50, 150)
        
        # Find contours
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Filter contours by size
        min_contour_area = (width * height) * 0.01  # Min 1% of image area
        filtered_contours = [c for c in contours if cv2.contourArea(c) > min_contour_area]
        
        # Create results
        detected_objects = []
        
        for i, contour in enumerate(filtered_contours):
            # Get bounding rectangle
            x, y, w, h = cv2.boundingRect(contour)
            
            # Calculate center point
            center_x = x + w/2
            center_y = y + h/2
            
            # Extract region of interest
            roi = image[y:y+h, x:x+w]
            
            # Calculate simple color features (mean color)
            if roi.size > 0:  # Make sure ROI is not empty
                mean_color = np.mean(roi, axis=(0, 1)).tolist()
            else:
                mean_color = [0, 0, 0]
            
            # Determine simple shape features
            # Approximating the contour with a simpler polygon
            epsilon = 0.04 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, epsilon, True)
            
            # Determine shape based on number of vertices
            if len(approx) == 3:
                shape = "triangle"
            elif len(approx) == 4:
                # Check if it's a square or rectangle
                x, y, w, h = cv2.boundingRect(approx)
                aspect_ratio = float(w) / h
                if 0.95 <= aspect_ratio <= 1.05:
                    shape = "square"
                else:
                    shape = "rectangle"
            elif len(approx) == 5:
                shape = "pentagon"
            elif len(approx) >= 6:
                shape = "complex"
            else:
                shape = "unknown"
            
            # Normalize coordinates to 0-1 range
            normalized_contour = []
            for point in contour:
                px, py = point[0]
                normalized_contour.append([float(px) / width, float(py) / height])
            
            # Add object to results
            detected_objects.append({
                "id": i,
                "type": shape,
                "confidence": 0.7,  # Placeholder confidence
                "position": {
                    "x": float(x) / width,
                    "y": float(y) / height,
                    "width": float(w) / width, 
                    "height": float(h) / height,
                    "center": [float(center_x) / width, float(center_y) / height]
                },
                "contour": normalized_contour,
                "color": {
                    "mean": mean_color
                }
            })
        
        # Return the results
        result = {
            "detected_objects": detected_objects,
            "count": len(detected_objects)
        }
        
        log_event(f"Object detection completed with {len(detected_objects)} objects found")
        return result
        
    except Exception as e:
        log_event(f"Object detection error: {str(e)}")
        return {"error": f"Object detection error: {str(e)}"}