import json

def clean_text_content(text_data):
    """
    Clean and filter text data based on confidence scores
    
    Args:
        text_data (list): List of text data objects with text and confidence
        
    Returns:
        str: Cleaned and joined text
    """
    filtered = [t["text"] for t in text_data if len(t["text"]) > 1 and t["confidence"] > 0.6]
    return " ".join(filtered)

def generate_dalle_prompt(metadata, summary, text_data, context="portrait"):
    """
    Generate a prompt for image generation based on analysis data
    
    Args:
        metadata (dict): Image metadata
        summary (dict): Summary data
        text_data (list): Text data from OCR
        context (str): Context type (portrait, document, scene)
        
    Returns:
        str: Generated prompt
    """
    description = summary.get("description", "")
    words = clean_text_content(text_data)
    
    prompt = f"A high-quality {context} with details: {description}. "
    if words:
        prompt += f"Visible markings: {words}. "
    
    # Style enhancement
    prompt += "Realistic lighting, emotionally neutral expression. Natural background or soft blur. Professional depth of field."
    
    return prompt