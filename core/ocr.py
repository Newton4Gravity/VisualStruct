import cv2
import numpy as np
import os
import tempfile
import json
from datetime import datetime
import pytesseract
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

def perform_ocr(image_path):
    """
    Perform OCR on an image using pytesseract
    
    Args:
        image_path (str): Path to the image file
        
    Returns:
        dict: OCR results with text and positions
    """
    try:
        # Load image with OpenCV for preprocessing
        image = cv2.imread(image_path)
        if image is None:
            log_event(f"Failed to load image for OCR: {image_path}")
            return {"error": "Failed to load image"}
        
        # Optional: Preprocessing to improve OCR results
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Apply slight Gaussian blur to reduce noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Adaptive thresholding to handle different lighting conditions
        threshold = cv2.adaptiveThreshold(
            blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
            cv2.THRESH_BINARY_INV, 11, 2
        )
        
        # Save preprocessed image temporarily
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as temp_file:
            preprocessed_path = temp_file.name
            cv2.imwrite(preprocessed_path, threshold)
        
        try:
            # Use pytesseract for OCR
            # Process original image
            original_img = Image.open(image_path)
            original_text = pytesseract.image_to_string(original_img)
            original_data = pytesseract.image_to_data(original_img, output_type=pytesseract.Output.DICT)
            
            # Process preprocessed image
            preprocessed_img = Image.open(preprocessed_path)
            preprocessed_text = pytesseract.image_to_string(preprocessed_img)
            preprocessed_data = pytesseract.image_to_data(preprocessed_img, output_type=pytesseract.Output.DICT)
            
            # Combine results
            combined_results = []
            
            # Process original results
            for i in range(len(original_data['text'])):
                if original_data['text'][i].strip():
                    # Filter out empty strings
                    text = original_data['text'][i]
                    confidence = float(original_data['conf'][i]) / 100.0 if original_data['conf'][i] > 0 else 0.5
                    x, y, w, h = (
                        original_data['left'][i],
                        original_data['top'][i],
                        original_data['width'][i],
                        original_data['height'][i]
                    )
                    
                    # Only add if confidence is reasonable
                    if confidence > 0.2:  # Lower threshold for tesseract
                        combined_results.append({
                            "text": text,
                            "confidence": confidence,
                            "position": [
                                [float(x), float(y)],
                                [float(x + w), float(y)],
                                [float(x + w), float(y + h)],
                                [float(x), float(y + h)]
                            ],
                            "source": "original"
                        })
            
            # Process preprocessed results - only add if not already in results
            for i in range(len(preprocessed_data['text'])):
                if preprocessed_data['text'][i].strip():
                    text = preprocessed_data['text'][i]
                    confidence = float(preprocessed_data['conf'][i]) / 100.0 if preprocessed_data['conf'][i] > 0 else 0.5
                    x, y, w, h = (
                        preprocessed_data['left'][i],
                        preprocessed_data['top'][i],
                        preprocessed_data['width'][i],
                        preprocessed_data['height'][i]
                    )
                    
                    # Check if this text already exists in combined_results
                    exists = False
                    for existing in combined_results:
                        if existing["text"] == text:
                            if confidence > existing["confidence"]:
                                existing["confidence"] = confidence
                                existing["source"] = "preprocessed"
                            exists = True
                            break
                    
                    # Only add if confidence is reasonable and not a duplicate
                    if not exists and confidence > 0.2:
                        combined_results.append({
                            "text": text,
                            "confidence": confidence,
                            "position": [
                                [float(x), float(y)],
                                [float(x + w), float(y)],
                                [float(x + w), float(y + h)],
                                [float(x), float(y + h)]
                            ],
                            "source": "preprocessed"
                        })
            
            # Format results for the API response
            result = {
                "detected_text": combined_results,
                "text_summary": " ".join([item["text"] for item in combined_results])
            }
            
            log_event(f"OCR completed with {len(combined_results)} text regions detected")
            return result
            
        finally:
            # Clean up the temporary file
            if os.path.exists(preprocessed_path):
                os.unlink(preprocessed_path)
                
    except Exception as e:
        log_event(f"OCR error: {str(e)}")
        return {"error": f"OCR processing error: {str(e)}"}
