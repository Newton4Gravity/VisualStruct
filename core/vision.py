import cv2
import numpy as np
import os
import tempfile
import json
import logging
from datetime import datetime
from core.classifier import classify_image
from core.coreml_processor import detect_objects_with_coreml

# Configure logging
logging.basicConfig(level=logging.INFO, 
                  format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('vision')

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

def detect_objects(image_path, image_type=None):
    """
    Perform object detection on an image using CoreML (when available) or OpenCV
    
    Args:
        image_path (str): Path to the image file
        image_type (str, optional): Type of image (portrait, document, scene)
        
    Returns:
        dict: Detected objects with their positions and confidence scores
    """
    try:
        # First try using CoreML for object detection
        logger.info(f"Attempting CoreML object detection for: {image_path}")
        coreml_result = detect_objects_with_coreml(image_path)
        
        if coreml_result:
            log_event(f"Used CoreML to detect objects in image")
            # Format to match our expected return format
            return {
                "detected_objects": coreml_result["items"],
                "count": len(coreml_result["items"]),
                "image_type": image_type or "unknown"
            }
            
        # Fall back to OpenCV-based detection if CoreML fails
        logger.info(f"Falling back to OpenCV object detection for: {image_path}")
        
        # Load image
        image = cv2.imread(image_path)
        if image is None:
            log_event(f"Failed to load image for object detection: {image_path}")
            return {"error": "Failed to load image"}
        
        # Get image dimensions
        height, width = image.shape[:2]
        
        # If image_type is not provided, try to classify it
        if image_type is None:
            classification = classify_image(image_path)
            if "image_type" in classification:
                image_type = classification["image_type"]
            else:
                image_type = "document"  # Default
                log_event("Could not classify image, defaulting to document")
        
        # Create results
        detected_objects = []
        
        # Different object detection approach based on image type
        if image_type == "portrait":
            # Perform face detection using Haar Cascade
            face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.1, 5)
            
            # Check for upper body if faces are found
            upper_body_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_upperbody.xml')
            upper_bodies = upper_body_cascade.detectMultiScale(gray, 1.1, 5)
            
            # Process detected faces
            for i, (x, y, w, h) in enumerate(faces):
                # Calculate normalized coordinates
                nx = float(x) / width
                ny = float(y) / height
                nw = float(w) / width
                nh = float(h) / height
                
                # Extract face region
                face_roi = image[y:y+h, x:x+w]
                
                # Analyze face region for additional attributes
                has_glasses = False
                skin_tone = None
                expression = "neutral"
                
                # Simplified attribute detection (in a real system, use specialized models)
                # These are very basic heuristics and would be replaced with proper ML models
                
                # Detect glasses (very simplified)
                if face_roi.size > 0:
                    face_gray = cv2.cvtColor(face_roi, cv2.COLOR_BGR2GRAY)
                    edges = cv2.Canny(face_gray, 50, 150)
                    lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=20, minLineLength=w*0.2, maxLineGap=5)
                    if lines is not None and len(lines) > 5:
                        has_glasses = True
                
                # Simple skin tone detection
                if face_roi.size > 0:
                    face_hsv = cv2.cvtColor(face_roi, cv2.COLOR_BGR2HSV)
                    h, s, v = cv2.split(face_hsv)
                    mean_h = np.mean(h)
                    mean_s = np.mean(s)
                    mean_v = np.mean(v)
                    
                    if 0 <= mean_h <= 50 and 20 <= mean_s <= 170 and 50 <= mean_v <= 230:
                        skin_tone = "detected"
                
                # Add face to detected objects
                detected_objects.append({
                    "id": i,
                    "label": "face",
                    "type": "face",
                    "confidence": 0.85,  # Confidence from face detector
                    "position": {
                        "x": nx,
                        "y": ny,
                        "width": nw,
                        "height": nh,
                        "center": [nx + nw/2, ny + nh/2]
                    },
                    "attributes": {
                        "glasses": has_glasses,
                        "skin_tone": skin_tone,
                        "expression": expression
                    }
                })
            
            # Process detected upper bodies
            for i, (x, y, w, h) in enumerate(upper_bodies):
                # Check for overlap with faces to avoid duplication
                is_duplicate = False
                for face in faces:
                    fx, fy, fw, fh = face
                    # If face is within this upper body region, skip it
                    if fx > x and fy > y and fx + fw < x + w and fy + fh < y + h:
                        is_duplicate = True
                        break
                
                if not is_duplicate:
                    # Calculate normalized coordinates
                    nx = float(x) / width
                    ny = float(y) / height
                    nw = float(w) / width
                    nh = float(h) / height
                    
                    # Add body to detected objects
                    detected_objects.append({
                        "id": len(faces) + i,
                        "label": "person",
                        "type": "person",
                        "confidence": 0.75,  # Confidence from upper body detector
                        "position": {
                            "x": nx,
                            "y": ny,
                            "width": nw,
                            "height": nh,
                            "center": [nx + nw/2, ny + nh/2]
                        }
                    })
            
            # If no faces or bodies were found, try to find a person
            if not detected_objects:
                # Basic person detection using edge detection and contour analysis
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
                blurred = cv2.GaussianBlur(gray, (5, 5), 0)
                edges = cv2.Canny(blurred, 50, 150)
                contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                
                # Filter large contours that might represent a person
                for i, contour in enumerate(contours):
                    area = cv2.contourArea(contour)
                    if area > (width * height * 0.15):  # At least 15% of image
                        x, y, w, h = cv2.boundingRect(contour)
                        
                        # Person typically has height > width
                        aspect_ratio = h / float(w) if w > 0 else 0
                        if aspect_ratio > 1.2:  # Height significantly more than width
                            # Calculate normalized coordinates
                            nx = float(x) / width
                            ny = float(y) / height
                            nw = float(w) / width
                            nh = float(h) / height
                            
                            detected_objects.append({
                                "id": 0,
                                "label": "person",
                                "type": "person",
                                "confidence": 0.6,  # Lower confidence for basic detection
                                "position": {
                                    "x": nx,
                                    "y": ny,
                                    "width": nw,
                                    "height": nh,
                                    "center": [nx + nw/2, ny + nh/2]
                                }
                            })
                            break  # Just find the largest potential person
        
        else:  # Handle document and scene types (or default)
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
            
            # For scenes, also try to detect common objects (very simplified)
            object_detections = []
            if image_type == "scene":
                # Check for sky (simplified: look for blue top region)
                top_region = image[0:int(height*0.3), 0:width]
                hsv_top = cv2.cvtColor(top_region, cv2.COLOR_BGR2HSV)
                
                # Blue range in HSV
                lower_blue = np.array([100, 40, 40])
                upper_blue = np.array([140, 255, 255])
                blue_mask = cv2.inRange(hsv_top, lower_blue, upper_blue)
                
                if np.sum(blue_mask) > (top_region.shape[0] * top_region.shape[1] * 0.4):
                    object_detections.append({
                        "label": "sky",
                        "type": "sky",
                        "confidence": 0.7,
                        "position": {
                            "x": 0,
                            "y": 0,
                            "width": 1.0,
                            "height": 0.3,
                            "center": [0.5, 0.15]
                        }
                    })
                
                # Check for ground/floor (simplified)
                bottom_region = image[int(height*0.7):height, 0:width]
                hsv_bottom = cv2.cvtColor(bottom_region, cv2.COLOR_BGR2HSV)
                
                # Green/brown range for ground
                lower_ground = np.array([20, 40, 40])
                upper_ground = np.array([100, 255, 255])
                ground_mask = cv2.inRange(hsv_bottom, lower_ground, upper_ground)
                
                if np.sum(ground_mask) > (bottom_region.shape[0] * bottom_region.shape[1] * 0.4):
                    object_detections.append({
                        "label": "ground",
                        "type": "ground",
                        "confidence": 0.6,
                        "position": {
                            "x": 0,
                            "y": 0.7,
                            "width": 1.0,
                            "height": 0.3,
                            "center": [0.5, 0.85]
                        }
                    })
            
            # Process the detected objects from contour analysis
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
                    "id": i + len(object_detections),
                    "label": shape,
                    "type": shape,
                    "confidence": 0.7,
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
            
            # Add any detected scene objects to the results
            detected_objects.extend(object_detections)
        
        # Return the results
        result = {
            "detected_objects": detected_objects,
            "count": len(detected_objects),
            "image_type": image_type
        }
        
        log_event(f"Object detection completed with {len(detected_objects)} objects found")
        return result
        
    except Exception as e:
        log_event(f"Object detection error: {str(e)}")
        return {"error": f"Object detection error: {str(e)}"}