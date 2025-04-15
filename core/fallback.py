"""
Fallback handling module for when text extraction and object detection fail.
Provides user-friendly messaging and fallback prompt generation for image models.
"""

import time
import logging

def generate_fallback_output(raw_data):
    """
    Generate a fallback output when text extraction or object detection fail,
    with improved diagnostics and more helpful user feedback.
    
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
    
    # Determine failure type for better diagnostics
    failure_type = None
    if failed_text and failed_visual:
        failure_type = "both"
    elif failed_text:
        failure_type = "text_only"
    elif failed_visual:
        failure_type = "visual_only"
    
    # Generate fallback if either text or visual processing failed significantly
    if failure_type:
        # Log the fallback with specific failure type
        logging.warning(f"Fallback mechanism triggered: {failure_type} failure detected")
        
        # Get metadata for the fallback
        metadata = raw_data.get("metadata", {})
        filename = metadata.get("filename", "unknown_file")
        orig_width = metadata.get("original_width", 0)
        orig_height = metadata.get("original_height", 0)
        width = metadata.get("width", 0)
        height = metadata.get("height", 0)
        img_format = metadata.get("format", "unknown")
        resize_ratio = metadata.get("resize_ratio", 1.0)
        img_mode = metadata.get("mode", "unknown")
        
        # Generate a suitable prompt based on the image type
        prompt_tone = "mysterious, digital"
        if "png" in img_format.lower() or metadata.get("mode", "") == "RGBA":
            format_desc = "PNG with transparency (RGBA)"
            prompt_style = "subtle textures with transparency"
        else:
            format_desc = img_format
            prompt_style = "subtle textures"
        
        # Create tailored messages based on failure type
        if failure_type == "both":
            reason = "Image processing failed: both text extraction and object detection unsuccessful."
            summary = "This image couldn't be fully processed. No readable text or recognizable objects were found."
            resolution = "Try a different image with clearer content or adjust lighting conditions."
        elif failure_type == "text_only":
            reason = "Image processing partially failed: text extraction unsuccessful."
            summary = "Objects were detected in this image, but no readable text could be extracted."
            resolution = "For document analysis, try using a clearer scan with better contrast."
        elif failure_type == "visual_only":
            reason = "Image processing partially failed: object detection unsuccessful."
            summary = "Text was extracted from this image, but no objects could be detected."
            resolution = "If this is a scene image, try using better lighting or a different angle."
        else:
            reason = "Image processing failed for unknown reasons."
            summary = "This image couldn't be processed correctly."
            resolution = "Try a different image or adjust image quality."
        
        # Get detailed diagnostic info if available
        visual_error = visual_content.get("error", "No specific error")
        text_error = raw_data.get("text_content", {}).get("error", "No specific error")
        
        # Detect potential image quality issues
        quality_issues = []
        if orig_width < 300 or orig_height < 300:
            quality_issues.append("low resolution")
        if img_mode in ["L", "1"]:
            quality_issues.append("grayscale or binary")
        if img_format.lower() in ["gif", "bmp", "tiff"]:
            quality_issues.append(f"potentially problematic format ({img_format})")
        
        quality_note = ""
        if quality_issues:
            quality_note = f"Image quality issues detected: {', '.join(quality_issues)}."
        
        # Create fallback response with improved diagnostics
        return {
            "status": "fallback_mode",
            "timestamp": time.time(),
            "reason": reason,
            "failure_type": failure_type,
            "suggested_resolution": resolution,
            "user_friendly_summary": f"{summary} {quality_note}",
            "technical_details": {
                "visual_processing_error": visual_error,
                "text_processing_error": text_error,
                "image_quality_issues": quality_issues,
                "image_format": img_format,
                "image_mode": img_mode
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
    Enhanced check to determine if fallback should be used based on text and object data,
    with improved intelligence about partial failures
    
    Args:
        text_data (dict): Text extraction results
        object_data (dict): Object detection results
        
    Returns:
        bool: True if fallback should be used
    """
    # Check for errors in processing
    object_error = "error" in object_data if object_data else True
    text_error = "error" in text_data if text_data else True
    
    # Check for empty text extraction
    no_text = not text_data.get("detected_text", []) if text_data else True
    
    # Check for minimal text (less than 10 characters total might indicate failed extraction)
    minimal_text = False
    if text_data and "detected_text" in text_data:
        total_chars = sum(len(block.get("text", "")) for block in text_data["detected_text"])
        minimal_text = 0 < total_chars < 10
    
    # Check for empty object detection
    no_objects = object_data.get("count", 0) == 0 if object_data else True
    
    # Check image type - documents without text or objects likely need fallback
    image_type = object_data.get("image_type", "unknown").lower() if object_data else "unknown"
    is_document = "document" in image_type
    
    # Use fallback if:
    # 1. Both text and object detection failed completely
    # 2. There was an error in object detection and no text or minimal text found
    # 3. It's classified as a document but no text was found
    # 4. There were explicit errors in both modules
    return ((no_text and no_objects) or 
            (object_error and (no_text or minimal_text)) or
            (is_document and no_text) or
            (text_error and object_error))