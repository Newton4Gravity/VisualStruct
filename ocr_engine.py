import pytesseract
from PIL import Image, ImageOps, ImageEnhance, ImageFilter
import numpy as np
import io
import logging
import os
import time

# Default configurations
OCR_CONFIG = '--psm 3 --oem 3'  # Default Tesseract config

# Optional: Try to import additional OCR engines
try:
    from paddleocr import PaddleOCR
    PADDLE_OCR_AVAILABLE = True
    paddle_ocr = PaddleOCR(use_angle_cls=True, lang='en', show_log=False)
    logging.info("PaddleOCR is available as a secondary OCR engine")
except ImportError:
    PADDLE_OCR_AVAILABLE = False
    logging.info("PaddleOCR not available, using only Tesseract")

def extract_text(image_path_or_object):
    """
    Extract text from an image using OCR with multiple fallback mechanisms
    
    Args:
        image_path_or_object: Path to the image file or PIL Image object
        
    Returns:
        dict: Dictionary containing extracted text data
    """
    start_time = time.time()
    try:
        # Handle both file paths and PIL image objects
        if isinstance(image_path_or_object, str):
            image = Image.open(image_path_or_object)
        else:
            image = image_path_or_object
            
        # Save original image dimensions for debugging
        original_width, original_height = image.size
        
        # Try primary OCR with the original image
        try:
            result = _run_primary_ocr(image)
            # If we got some text, return it
            if result.get("word_count", 0) > 5:
                result["processing_time"] = time.time() - start_time
                return result
        except Exception as e:
            logging.warning(f"Primary OCR on original image failed: {str(e)}")
        
        # If primary OCR failed or returned little text, try preprocessing and retrying
        try:
            # Try preprocessing the image for better OCR
            preprocessed = preprocess_image_for_ocr(image)
            result = _run_primary_ocr(preprocessed)
            if result.get("word_count", 0) > 0:
                result["processing_time"] = time.time() - start_time
                result["preprocessing_applied"] = True
                return result
        except Exception as e:
            logging.warning(f"OCR with preprocessing failed: {str(e)}")
        
        # If that failed too, try alternative resize and retry
        try:
            # Try a different scale
            width, height = image.size
            resized = image.resize((width // 2, height // 2), Image.LANCZOS)
            result = _run_primary_ocr(resized)
            if result.get("word_count", 0) > 0:
                result["processing_time"] = time.time() - start_time
                result["resize_applied"] = True
                return result
        except Exception as e:
            logging.warning(f"OCR with resizing failed: {str(e)}")
        
        # If still no good results, try secondary OCR engine if available
        if PADDLE_OCR_AVAILABLE:
            try:
                result = _run_secondary_ocr(image)
                if result.get("word_count", 0) > 0:
                    result["processing_time"] = time.time() - start_time
                    result["secondary_engine_used"] = True
                    return result
            except Exception as e:
                logging.warning(f"Secondary OCR engine failed: {str(e)}")
        
        # If everything failed, return empty result
        logging.error("All OCR attempts failed")
        return {
            "content": "",
            "detected_text": [],
            "text_summary": "No text could be extracted",
            "word_count": 0,
            "character_count": 0,
            "line_count": 0,
            "is_text_heavy": False,
            "processing_time": time.time() - start_time,
            "extraction_error": "All OCR methods failed" 
        }
        
    except Exception as e:
        logging.error(f"Error in OCR extraction pipeline: {str(e)}")
        return {
            "content": "",
            "detected_text": [],
            "text_summary": "Failed to extract text",
            "word_count": 0,
            "character_count": 0,
            "line_count": 0,
            "is_text_heavy": False,
            "error": str(e),
            "processing_time": time.time() - start_time
        }

def _run_primary_ocr(image):
    """Run the primary OCR engine (Tesseract)"""
    text = pytesseract.image_to_string(image, config=OCR_CONFIG)
    
    # Process extracted text
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    words = sum(len(line.split()) for line in lines)
    characters = sum(len(line) for line in lines)
    
    # Try to detect the language
    try:
        lang_data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
        langs = [lang for lang in lang_data.get('lang', []) if lang and lang != 'eng']
        dominant_lang = max(set(langs), key=langs.count) if langs else 'en'
    except:
        dominant_lang = 'en'  # Default
    
    return {
        "content": text,
        "detected_text": lines,
        "text_summary": " ".join(lines[:10]) if lines else "",
        "word_count": words,
        "character_count": characters,
        "line_count": len(lines),
        "is_text_heavy": bool(lines) and words > 50,
        "language": dominant_lang,
        "confidence": 0.9 if words > 20 else (0.7 if words > 5 else 0.5)
    }

def _run_secondary_ocr(image):
    """Run secondary OCR engine (PaddleOCR)"""
    # PaddleOCR requires numpy array
    if hasattr(image, 'convert'):
        # Convert PIL to numpy array
        img_array = np.array(image.convert('RGB'))
    else:
        img_array = image
    
    # Run PaddleOCR
    result = paddle_ocr.ocr(img_array, cls=True)
    
    # Extract text from PaddleOCR format
    extracted_text = []
    confidence_sum = 0
    confidence_count = 0
    
    for idx in range(len(result)):
        res = result[idx]
        for line in res:
            if len(line) >= 2:
                text = line[1][0]  # Text content
                conf = line[1][1]  # Confidence
                extracted_text.append(text)
                confidence_sum += conf
                confidence_count += 1
    
    # Process extracted text
    text = "\n".join(extracted_text)
    lines = extracted_text
    words = sum(len(line.split()) for line in lines)
    characters = sum(len(line) for line in lines)
    avg_confidence = confidence_sum / confidence_count if confidence_count else 0
    
    return {
        "content": text,
        "detected_text": lines,
        "text_summary": " ".join(lines[:10]) if lines else "",
        "word_count": words,
        "character_count": characters,
        "line_count": len(lines),
        "is_text_heavy": bool(lines) and words > 50,
        "language": "en",  # Default, PaddleOCR doesn't provide language info in this format
        "confidence": avg_confidence
    }

def preprocess_image_for_ocr(image):
    """
    Preprocess image to improve OCR accuracy
    
    Args:
        image: PIL Image object
        
    Returns:
        PIL Image: Preprocessed image
    """
    try:
        # Convert to grayscale
        gray = ImageOps.grayscale(image)
        
        # Auto-contrast to improve text/background separation
        contrast = ImageOps.autocontrast(gray, cutoff=0.5)
        
        # Apply slight sharpening to improve text edges
        sharpener = ImageEnhance.Sharpness(contrast)
        sharpened = sharpener.enhance(1.5)
        
        # Apply slight blur to reduce noise
        blurred = sharpened.filter(ImageFilter.GaussianBlur(radius=0.5))
        
        # Apply thresholding for better text extraction
        threshold = np.array(blurred)
        threshold = ((threshold > 170) * 255).astype(np.uint8)
        final = Image.fromarray(threshold)
        
        return final
    except Exception as e:
        logging.error(f"Image preprocessing failed: {str(e)}")
        return image  # Return original if preprocessing fails