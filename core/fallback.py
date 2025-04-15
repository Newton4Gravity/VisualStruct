"""
Fallback handling module for when text extraction and object detection fail.
Provides user-friendly messaging and fallback prompt generation for image models.
"""

import time
import logging

def generate_fallback_output(raw_data):
    """
    Generate a fallback output when both text and object detection fail.
    
    Args:
        raw_data (dict): The raw data from the processing pipeline
        
    Returns:
        dict or None: Fallback output if conditions are met, None otherwise
    """
    # Check if text extraction failed
    failed_text = not raw_data.get("text_content", {}).get("detected_text", [])
    
    # Check if object detection failed
    visual_content = raw_data.get("visual_content", {})
    failed_visual = visual_content.get("count", 0) == 0 or "error" in visual_content
    
    # If both failed, generate fallback output
    if failed_text and failed_visual:
        # Log the fallback
        logging.warning("Fallback mechanism triggered: no text or objects detected")
        
        # Get metadata for the fallback
        metadata = raw_data.get("metadata", {})
        filename = metadata.get("filename", "unknown_file")
        orig_width = metadata.get("original_width", 0)
        orig_height = metadata.get("original_height", 0)
        width = metadata.get("width", 0)
        height = metadata.get("height", 0)
        img_format = metadata.get("format", "unknown")
        resize_ratio = metadata.get("resize_ratio", 1.0)
        
        # Generate a suitable prompt based on the image type
        prompt_tone = "mysterious, digital"
        if "png" in img_format.lower() or metadata.get("mode", "") == "RGBA":
            format_desc = "PNG with transparency (RGBA)"
            prompt_style = "subtle textures with transparency"
        else:
            format_desc = img_format
            prompt_style = "subtle textures"
        
        # Create fallback response
        return {
            "status": "fallback_mode",
            "timestamp": time.time(),
            "reason": "Image failed parsing; no text or objects detected.",
            "suggested_prompt": f"Create a minimalist abstract image with {prompt_style}. Emphasize soft gradients and no text or clear figures. Could represent a corrupted or glitched document.",
            "user_friendly_summary": "This image couldn't be processed. No readable text or objects were found. It may be too abstract, damaged, or empty.",
            "prompt_for_generation": {
                "prompt_context": "Image failed automated parsing; fallback prompt generated.",
                "image_description": f"A {format_desc} image originally sized at {orig_width}x{orig_height}, resized to {width}x{height}. No readable text or detected objects. Possibly a blank, corrupted, or highly abstract image.",
                "suggested_prompt": f"Generate an abstract or minimalist image with faded or distorted visual elements. Avoid text. Emphasize high-resolution, {format_desc}, and subtle textures. Could represent a digital glitch or corrupted photo.",
                "style_hints": {
                    "mood": f"{prompt_tone} decay",
                    "color_palette": "neutral or glitched colors",
                    "format": format_desc,
                    "visual_density": "low",
                    "text_inclusion": "none"
                }
            },
            "metadata_snapshot": {
                "filename": filename,
                "original_size": f"{orig_width}x{orig_height}",
                "processed_size": f"{width}x{height}",
                "format": img_format,
                "resize_ratio": resize_ratio
            }
        }
    
    return None


def should_use_fallback(text_data, object_data):
    """
    Quick check if fallback should be used based on text and object data
    
    Args:
        text_data (dict): Text extraction results
        object_data (dict): Object detection results
        
    Returns:
        bool: True if fallback should be used
    """
    # Check for errors in object detection
    object_error = "error" in object_data
    
    # Check for empty text extraction
    no_text = not text_data.get("detected_text", []) 
    
    # Check for empty object detection
    no_objects = object_data.get("count", 0) == 0
    
    # Use fallback if either:
    # 1. Both text and object detection failed
    # 2. There was an error in object detection and no text found
    return (no_text and no_objects) or (object_error and no_text)