import json

# Define style maps that can be used for different artistic styles
STYLE_MAP = {
    "default": "Realistic lighting, emotionally neutral expression. Natural background or soft blur. Professional depth of field.",
    "ghibli": "Studio Ghibli-inspired, warm watercolor background, whimsical details.",
    "cinematic": "Cinematic lighting, dramatic tone, high dynamic range.",
    "minimal": "Minimalist portrait with clean background and soft tones."
}

def clean_text_content(text_data):
    """
    Filter and clean text content based on confidence and length
    
    Args:
        text_data (list): List of text detection objects
        
    Returns:
        str: Cleaned and filtered text joined together
    """
    if not text_data:
        return ""
        
    # Filter text by confidence and length
    filtered = [t["text"] for t in text_data if len(t["text"]) > 1 and t.get("confidence", 0) > 0.6]
    return " ".join(filtered)

def extract_important_objects(object_data):
    """
    Extract important objects from detection results
    
    Args:
        object_data (dict): Object detection results
        
    Returns:
        str: String describing important objects
    """
    if not object_data:
        return ""
        
    objects = object_data.get("detected_objects", [])
    important_objects = []
    
    for obj in objects:
        obj_type = obj.get("type", "")
        confidence = obj.get("confidence", 0)
        
        # Only include objects with reasonable confidence
        if confidence > 0.6 and obj_type not in ["face", "person"]:
            important_objects.append(obj_type)
    
    # Remove duplicates and join
    unique_objects = list(set(important_objects))
    if unique_objects:
        return ", ".join(unique_objects)
    return ""

def generate_dalle_prompt(metadata, summary, text_data, object_data=None, context="portrait", style="default"):
    """
    Generate a DALL-E prompt based on image analysis
    
    Args:
        metadata (dict): Image metadata
        summary (dict): Summary of image analysis
        text_data (list): Text detection results
        object_data (dict, optional): Object detection results
        context (str, optional): Context of the image (portrait, scene, etc.)
        style (str, optional): Style to use for the prompt
        
    Returns:
        str: Generated DALL-E prompt
    """
    # Get basic description from summary
    description = summary.get("description", "")
    
    # Get cleaned text content
    words = clean_text_content(text_data.get("detected_text", []))
    
    # Extract important objects
    objects = extract_important_objects(object_data) if object_data else ""
    
    # Start building the prompt
    prompt = f"A high-quality {context}"
    
    # Add details from description
    if description:
        prompt += f" with details: {description}"
    
    # Add objects if available
    if objects:
        prompt += f" Including visible objects: {objects}."
    
    # Add text if available
    if words:
        prompt += f" Text elements include: '{words}'."
    
    # Add style enhancement
    style_text = STYLE_MAP.get(style, STYLE_MAP["default"])
    prompt += f" {style_text}"
    
    return prompt

def custom_prompt_for_portrait(metadata, summary, text_data, object_data=None, style="default"):
    """
    Generate a specialized prompt for portrait images
    
    Args:
        metadata (dict): Image metadata
        summary (dict): Summary of image analysis
        text_data (list): Text detection results
        object_data (dict, optional): Object detection results
        style (str, optional): Style to use for the prompt
        
    Returns:
        str: Generated DALL-E prompt for portrait
    """
    face_count = summary.get("object_types", {}).get("face", 0) 
    person_count = summary.get("object_types", {}).get("person", 0)
    
    # Determine the subject count (prioritize "one person" for single portraits)
    subject_description = "a person"
    if face_count == 1 or person_count == 1:
        subject_description = "one person"
    elif face_count > 1:
        subject_description = f"{face_count} people"
    elif person_count > 1:
        subject_description = f"{person_count} people"
    
    # Start with a portrait-specific prompt
    prompt = f"A professional portrait photograph of {subject_description}"
    
    # Add lighting and composition details based on style
    if style == "cinematic":
        prompt += ", with dramatic cinematic lighting, shallow depth of field"
    elif style == "minimal":
        prompt += ", against a clean minimal background with soft neutral tones"
    elif style == "ghibli":
        prompt += ", in Studio Ghibli style with whimsical details and warm colors"
    else:
        prompt += ", with professional lighting, soft natural background, and balanced composition"
    
    # Add any detected text if it's relevant
    words = clean_text_content(text_data.get("detected_text", []))
    if words and len(words) < 50:  # Only include short text
        prompt += f". Text visible: '{words}'"
    
    return prompt