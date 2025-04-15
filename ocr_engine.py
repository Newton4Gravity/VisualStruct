import pytesseract
from PIL import Image
import logging

def extract_text(image_path_or_object):
    """
    Extract text from an image using pytesseract OCR
    
    Args:
        image_path_or_object: Path to the image file or PIL Image object
        
    Returns:
        dict: Dictionary containing extracted text data
    """
    try:
        # Handle both file paths and PIL image objects
        if isinstance(image_path_or_object, str):
            image = Image.open(image_path_or_object)
        else:
            image = image_path_or_object
            
        # Run OCR
        text = pytesseract.image_to_string(image)
        
        # Process extracted text
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        words = sum(len(line.split()) for line in lines)
        characters = sum(len(line) for line in lines)
        
        return {
            "content": text,
            "detected_text": lines,
            "text_summary": " ".join(lines[:10]) if lines else "",
            "word_count": words,
            "character_count": characters,
            "line_count": len(lines),
            "is_text_heavy": bool(lines) and words > 50
        }
        
    except Exception as e:
        logging.error(f"Error in OCR extraction: {str(e)}")
        return {
            "content": "",
            "detected_text": [],
            "text_summary": "Failed to extract text",
            "error": str(e)
        }