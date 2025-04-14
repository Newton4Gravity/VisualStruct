"""
Prompt Generator Module for VisualStruct

This module provides functions to generate optimized prompts for text-to-image
models like DALL-E or Stable Diffusion based on image analysis.
"""

import os
import json
import re
from datetime import datetime

# Create logs directory
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

def log_event(event: str):
    """
    Log an event to the prompt_generator_log.json file
    
    Args:
        event (str): The event to log
    """
    timestamp = datetime.now().isoformat()
    log_entry = {"timestamp": timestamp, "event": event}
    
    log_file = os.path.join(LOG_DIR, "prompt_generator_log.json")
    
    # Create or append to log file
    if os.path.exists(log_file):
        try:
            with open(log_file, 'r') as f:
                logs = json.load(f)
        except json.JSONDecodeError:
            logs = []
    else:
        logs = []
    
    logs.append(log_entry)
    
    with open(log_file, 'w') as f:
        json.dump(logs, f, indent=2)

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
    
    # If text_data is already a string, return it
    if isinstance(text_data, str):
        return text_data
        
    # Extract text blocks with confidence above threshold
    confidence_threshold = 0.65
    min_length = 3
    
    cleaned_blocks = []
    
    # Handle different text data formats
    if isinstance(text_data, dict) and "blocks" in text_data:
        blocks = text_data["blocks"]
    elif isinstance(text_data, list):
        blocks = text_data
    else:
        # If format is unknown, log and return empty string
        log_event(f"Unknown text data format: {type(text_data)}")
        return ""
        
    for block in blocks:
        if isinstance(block, dict):
            # Extract text and confidence if available
            text = block.get("text", "")
            confidence = block.get("confidence", 0)
            
            # Skip short or low-confidence text
            if len(text) >= min_length and confidence >= confidence_threshold:
                # Clean the text
                text = re.sub(r'[^\w\s.,;:!?()-]', '', text)
                if text.strip():
                    cleaned_blocks.append(text)
    
    # Join the cleaned blocks
    return " ".join(cleaned_blocks)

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
        
    # Handle if object_data is already a string
    if isinstance(object_data, str):
        return object_data
        
    # Extract objects with confidence above threshold
    confidence_threshold = 0.60
    important_objects = []
    
    # Handle different object data formats
    if isinstance(object_data, dict) and "objects" in object_data:
        objects = object_data["objects"]
    elif isinstance(object_data, list):
        objects = object_data
    else:
        # If format is unknown, log and return empty string
        log_event(f"Unknown object data format: {type(object_data)}")
        return ""
    
    for obj in objects:
        if isinstance(obj, dict):
            # Extract object class and confidence if available
            obj_class = obj.get("class", "")
            confidence = obj.get("confidence", 0)
            
            # Only include high-confidence objects
            if confidence >= confidence_threshold and obj_class:
                important_objects.append(obj_class)
    
    # Remove duplicates
    important_objects = list(set(important_objects))
    
    # Join the objects
    if important_objects:
        return ", ".join(important_objects)
    else:
        return ""

def generate_dalle_prompt(metadata, summary, text_data, object_data=None, context="document", style="default"):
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
    log_event(f"Generating DALL-E prompt for image type: {context}")
    
    # Extract clean text and objects
    clean_text = clean_text_content(text_data)
    objects = extract_important_objects(object_data)
    
    # Get image dimensions
    width = metadata.get("width", 1024)
    height = metadata.get("height", 1024)
    aspect_ratio = "portrait" if height > width else "landscape" if width > height else "square"
    
    # Get summary data if available
    scene_description = summary.get("scene_description", "")
    primary_subject = summary.get("primary_subject", "")
    document_type = summary.get("document_type", "")
    
    # Generate different prompts based on context
    if context == "portrait":
        return custom_prompt_for_portrait(metadata, summary, text_data, object_data, style)
    elif context == "document":
        return custom_prompt_for_document(clean_text, document_type, style)
    elif context == "scene":
        return custom_prompt_for_scene(scene_description, objects, style)
    else:
        return custom_prompt_for_generic(clean_text, objects, style)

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
    log_event("Generating portrait prompt")
    
    # Extract portrait features
    clean_text = clean_text_content(text_data)
    objects = extract_important_objects(object_data)
    
    # Get summary data if available
    scene_description = summary.get("scene_description", "")
    primary_subject = summary.get("primary_subject", "")
    
    # Base prompt elements
    person_count = 1  # Default to single person
    if "person_count" in summary:
        try:
            person_count = int(summary["person_count"])
        except (ValueError, TypeError):
            person_count = 1
    
    gender = summary.get("gender", "")
    age_group = summary.get("age_group", "adult")
    expression = summary.get("expression", "neutral")
    
    # Identify key features
    has_glasses = "glasses" in objects.lower() if objects else False
    has_beard = any(x in objects.lower() for x in ["beard", "mustache"]) if objects else False
    has_hat = "hat" in objects.lower() if objects else False
    
    # Background context from scene description
    background = "simple background"
    if scene_description:
        # Extract background elements
        background_elements = re.findall(r'in front of (.*?)(?:,|\.|\s|$)', scene_description)
        if background_elements:
            background = background_elements[0]
        elif "standing in" in scene_description:
            background = scene_description.split("standing in")[1].strip()
        elif "sitting in" in scene_description:
            background = scene_description.split("sitting in")[1].strip()
    
    # Style-specific elements
    style_elements = {
        "default": "professional quality, highly detailed, realistic",
        "cinematic": "cinematic style, film grain, dramatic lighting, shallow depth of field",
        "minimal": "minimalist style, clean background, soft lighting, elegant composition",
        "ghibli": "Studio Ghibli style, animated, colorful, whimsical, soft lighting",
    }
    
    # Create pose description
    pose = "facing forward"
    if "pose" in summary:
        pose = summary["pose"]
    
    # Assemble the prompt
    prompt_elements = []
    
    # Person description
    person_desc = ""
    if person_count > 1:
        person_desc = f"Portrait of {person_count} people, "
    else:
        gender_prefix = ""
        if gender.lower() in ["male", "man", "boy"]:
            gender_prefix = "male "
        elif gender.lower() in ["female", "woman", "girl"]:
            gender_prefix = "female "
            
        age_desc = ""
        if age_group.lower() in ["child", "kid", "young"]:
            age_desc = "young "
        elif age_group.lower() in ["elderly", "senior", "old"]:
            age_desc = "elderly "
            
        person_desc = f"Portrait of {gender_prefix}{age_desc}person, "
    
    prompt_elements.append(person_desc)
    
    # Add pose
    prompt_elements.append(f"{pose}, ")
    
    # Add expression if available
    if expression and expression.lower() not in ["neutral", "normal"]:
        prompt_elements.append(f"with {expression} expression, ")
    
    # Add notable features
    features = []
    if has_glasses:
        features.append("wearing glasses")
    if has_beard:
        features.append("with beard")
    if has_hat:
        features.append("wearing hat")
    
    if features:
        prompt_elements.append(", ".join(features) + ", ")
    
    # Add background
    prompt_elements.append(f"with {background}, ")
    
    # Add clothing or other important objects if detected
    important_objects = [o for o in objects.split(", ") if o.lower() not in ["person", "face", "glasses", "beard", "hat"]] if objects else []
    if important_objects:
        prompt_elements.append(f"with {', '.join(important_objects[:3])}, ")
    
    # Add style elements
    prompt_elements.append(style_elements.get(style, style_elements["default"]))
    
    # Combine prompt elements
    prompt = "".join(prompt_elements)
    
    # Clean up any double spaces or comma sequences
    prompt = re.sub(r'\s+', ' ', prompt)
    prompt = re.sub(r',\s*,', ',', prompt)
    
    return prompt

def custom_prompt_for_document(text_content, document_type, style="default"):
    """
    Generate a specialized prompt for document images
    
    Args:
        text_content (str): Extracted text content
        document_type (str): Type of document
        style (str): Style to use for prompt
        
    Returns:
        str: Generated DALL-E prompt for document
    """
    log_event("Generating document prompt")
    
    # Extract key information from text
    if not document_type:
        # Try to identify document type from content
        if re.search(r'invoice|bill|total|amount due', text_content, re.I):
            document_type = "invoice"
        elif re.search(r'resume|cv|curriculum vitae|experience|education', text_content, re.I):
            document_type = "resume"
        elif re.search(r'report|analysis|findings|conclusion', text_content, re.I):
            document_type = "report"
        elif re.search(r'certificate|diploma|award', text_content, re.I):
            document_type = "certificate"
        else:
            document_type = "document"
    
    # Style-specific elements
    style_elements = {
        "default": "professional quality, clean design, realistic",
        "cinematic": "dramatic presentation, high contrast, elegant typography",
        "minimal": "minimalist design, clean layout, modern typography",
        "ghibli": "whimsical design, illustrative elements, hand-drawn quality",
    }
    
    # Create document description
    doc_desc = f"A professional {document_type}"
    
    # Get key topics (for reports, articles)
    topics = []
    if len(text_content) > 20:
        # Extract potential topics from text (nouns following "about", "regarding", etc.)
        potential_topics = re.findall(r'(?:about|regarding|concerning) (\w+(?:\s\w+){0,3})', text_content)
        if potential_topics:
            topics = potential_topics[:2]  # Limit to 2 topics
    
    # Assemble the prompt
    prompt_elements = [doc_desc]
    
    if topics:
        prompt_elements.append(f" about {', '.join(topics)}")
    
    prompt_elements.append(f", {style_elements.get(style, style_elements['default'])}")
    
    # Design elements based on document type
    if document_type == "invoice":
        prompt_elements.append(", with organized sections for items, quantities, and prices")
    elif document_type == "resume":
        prompt_elements.append(", with clearly organized sections for experience, skills, and education")
    elif document_type == "report":
        prompt_elements.append(", with charts, structured sections, and professional header")
    elif document_type == "certificate":
        prompt_elements.append(", with elegant border, official seal, and professional typography")
    else:
        prompt_elements.append(", with clean layout and professional typography")
    
    # Combine prompt elements
    prompt = "".join(prompt_elements)
    
    return prompt

def custom_prompt_for_scene(scene_description, objects, style="default"):
    """
    Generate a specialized prompt for scene images
    
    Args:
        scene_description (str): Description of the scene
        objects (str): Detected objects
        style (str): Style to use for prompt
        
    Returns:
        str: Generated DALL-E prompt for scene
    """
    log_event("Generating scene prompt")
    
    # Style-specific elements
    style_elements = {
        "default": "professional photography, high quality, detailed",
        "cinematic": "cinematic shot, film grain, dramatic lighting, widescreen composition",
        "minimal": "minimalist photography, clean composition, balanced lighting",
        "ghibli": "Studio Ghibli style, animated scene, vibrant colors, whimsical",
    }
    
    # Time of day and weather indicators
    time_indicators = ["night", "day", "evening", "morning", "sunset", "sunrise", "dusk", "dawn"]
    weather_indicators = ["sunny", "rainy", "cloudy", "snowy", "foggy", "misty", "stormy"]
    
    # Parse scene elements
    time_of_day = ""
    weather = ""
    
    for indicator in time_indicators:
        if indicator in scene_description.lower():
            time_of_day = indicator
            break
            
    for indicator in weather_indicators:
        if indicator in scene_description.lower():
            weather = indicator
            break
    
    # Base scene elements
    if not scene_description:
        if objects:
            scene_description = f"A scene with {objects}"
        else:
            scene_description = "A beautiful landscape"
    
    # Add time and weather if detected
    scene_elements = [scene_description]
    if time_of_day:
        scene_elements.append(f" during {time_of_day}")
    if weather:
        scene_elements.append(f" with {weather} weather")
    
    # Add style elements
    scene_elements.append(f", {style_elements.get(style, style_elements['default'])}")
    
    # Combine prompt elements
    prompt = "".join(scene_elements)
    
    return prompt

def custom_prompt_for_generic(text_content, objects, style="default"):
    """
    Generate a prompt for generic images that don't fit other categories
    
    Args:
        text_content (str): Extracted text content
        objects (str): Detected objects
        style (str): Style to use for prompt
        
    Returns:
        str: Generated prompt for generic image
    """
    log_event("Generating generic prompt")
    
    # Style-specific elements
    style_elements = {
        "default": "professional quality, detailed, realistic",
        "cinematic": "cinematic style, dramatic lighting, film composition",
        "minimal": "minimalist style, clean composition, balanced elements",
        "ghibli": "Studio Ghibli style, animated, colorful, whimsical",
    }
    
    # Create base description
    if objects:
        base_desc = f"An image featuring {objects}"
    else:
        base_desc = "A detailed image"
    
    # Add text if available
    text_element = ""
    if text_content and len(text_content) < 50:  # Only include short text
        text_element = f" with text saying '{text_content}',"
    
    # Combine elements
    prompt = f"{base_desc}{text_element}, {style_elements.get(style, style_elements['default'])}"
    
    return prompt