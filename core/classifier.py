import cv2
import numpy as np
from PIL import Image
import json
from datetime import datetime
import os
import logging
from core.coreml_processor import classify_image_with_coreml

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('classifier')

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

def classify_image(image_path):
    """
    Classify an image as a document, portrait, or scene
    
    Args:
        image_path (str): Path to the image file
        
    Returns:
        dict: Classification results with image type and confidence
    """
    try:
        # First, try to use CoreML for classification
        logger.info(f"Attempting CoreML classification for: {image_path}")
        coreml_result = classify_image_with_coreml(image_path)
        
        if coreml_result:
            log_event(f"Used CoreML to classify image as {coreml_result['image_type']}")
            return coreml_result
            
        # Fall back to OpenCV-based classification if CoreML fails
        logger.info(f"Falling back to OpenCV classification for: {image_path}")
        
        # Load image
        image = cv2.imread(image_path)
        if image is None:
            log_event(f"Failed to load image for classification: {image_path}")
            return {"error": "Failed to load image"}
        
        # Get image dimensions
        height, width = image.shape[:2]
        
        # Convert to RGB for face detection
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # 1. Face Detection - using Haar Cascade for simplicity
        # In a production system, we would use a more robust model like MTCNN or YOLO
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = face_cascade.detectMultiScale(rgb_image, 1.1, 5)
        
        # 2. Text Detection - check for significant text areas
        # Convert to grayscale for text detection
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        # Apply thresholding
        _, binary = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY_INV)
        # Find contours
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Filter contours by size to identify potential text areas
        text_contours = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            area = w * h
            aspect_ratio = w / float(h) if h > 0 else 0
            
            # Text typically has specific aspect ratios and sizes
            if area > 100 and area < (width * height * 0.1) and aspect_ratio > 0.1 and aspect_ratio < 10:
                text_contours.append(contour)
        
        # 3. Check for document-like structure
        # Documents often have:
        # - Rectangular layout
        # - Horizontal lines of text
        # - Relatively uniform distribution of content
        
        # Check for horizontal lines that might indicate text lines in a document
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=100, minLineLength=width*0.3, maxLineGap=20)
        
        horizontal_lines = 0
        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0]
                angle = np.abs(np.arctan2(y2 - y1, x2 - x1) * 180 / np.pi)
                # Horizontal lines have angles close to 0 or 180
                if angle < 10 or angle > 170:
                    horizontal_lines += 1
        
        # 4. Make classification decision
        face_count = len(faces)
        text_region_count = len(text_contours)
        
        # Classification logic
        # Portrait: Has clear faces, limited text regions
        # Document: Has many text regions, possibly horizontal lines, few or no faces
        # Scene: Has neither clear document structure nor portrait characteristics
        
        # IMPROVED PORTRAIT DETECTION - prioritize finding faces
        if face_count > 0:
            # Calculate total face area
            face_area_total = 0
            for (x, y, w, h) in faces:
                face_area = w * h
                face_area_total += face_area
            
            face_ratio = face_area_total / (width * height)
            
            # More generous threshold for portrait detection
            # Changed from 0.05 to 0.01 to catch more subtle portraits
            if face_ratio > 0.01:
                image_type = "portrait"
                confidence = min(0.7 + face_ratio, 0.95)  # Higher confidence for larger faces
                
                # Only override portrait if extremely document-like
                # Requires much more evidence to overrule a face detection
                if text_region_count > 40 and horizontal_lines > 10:
                    if text_region_count > face_count * 20:  # Need much more text to override portrait
                        image_type = "document"
                        confidence = 0.65  # Lower confidence for this edge case
            else:
                # Even small faces often indicate a portrait or scene with people
                # Bias toward portrait for any face detection
                if face_count >= 1:
                    image_type = "portrait"  # Assume portrait even with small faces
                    confidence = 0.7
                else:
                    image_type = "scene"
                    confidence = 0.6
        elif text_region_count > 15 or horizontal_lines > 5:
            image_type = "document"
            confidence = min(0.6 + (text_region_count / 100), 0.95)
        else:
            # Neither clear portrait nor document
            image_type = "scene"
            confidence = 0.7
        
        # Log the classification
        log_event(f"Image classified as {image_type} with confidence {confidence:.2f}")
        
        return {
            "image_type": image_type,
            "confidence": float(confidence),
            "features": {
                "face_count": face_count,
                "text_region_count": text_region_count,
                "horizontal_line_count": horizontal_lines if lines is not None else 0
            }
        }
        
    except Exception as e:
        log_event(f"Classification error: {str(e)}")
        return {"error": f"Classification error: {str(e)}"}