import cv2
import numpy as np
from PIL import Image
import json
from datetime import datetime
import os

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
        # Adjusted parameters for more conservative face detection:
        # - Increased scale factor from 1.1 to 1.3 (requires features to be more clearly defined)
        # - Increased minNeighbors from 5 to 8 (requires more consensus to detect a face)
        # - Added minSize to ignore very small detections
        faces = face_cascade.detectMultiScale(
            rgb_image, 
            scaleFactor=1.3,  # More conservative scaling (was 1.1)
            minNeighbors=8,   # Require more consensus (was 5)
            minSize=(30, 30)  # Minimum face size
        )
        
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
        
        if face_count > 0 and face_count <= 3:
            # Check if face is dominant in the image (occupies significant area)
            face_area_total = 0
            for (x, y, w, h) in faces:
                face_area = w * h
                face_area_total += face_area
            
            face_ratio = face_area_total / (width * height)
            
            if face_ratio > 0.05:  # Face occupies more than 5% of image
                image_type = "portrait"
                confidence = min(0.7 + face_ratio, 0.95)  # Higher confidence for larger faces
                
                # Double-check: if there's a lot of text, might be a document with a face
                if text_region_count > 20 and horizontal_lines > 5:
                    if text_region_count > face_count * 10:  # Much more text than faces
                        image_type = "document"
                        confidence = 0.7
            else:
                # Small faces might be part of a scene
                image_type = "scene"
                confidence = 0.6
        elif text_region_count > 10 or horizontal_lines > 5:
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