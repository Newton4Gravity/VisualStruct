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
        
        # Determine dominant color palette based on format
        color_palette = "neutral or muted colors"
        if img_format.lower() in ["png", "webp"]:
            color_palette = "neutral or transparency-friendly colors"
        elif img_mode in ["L", "1"]:
            color_palette = "grayscale or monochrome"
            
        # Generate prompt based on characteristics
        if failure_type == "both":
            suggested_prompt = f"Create a minimalist abstract image with {prompt_style}. Emphasize {format_desc}, soft gradients, and no text or clear figures."
        elif failure_type == "text_only":
            suggested_prompt = f"Create an image with abstract shapes that might represent the detected objects. Use {prompt_style} and avoid adding any text."
        elif failure_type == "visual_only":
            suggested_prompt = f"Create an abstract representation of a document or text with {prompt_style}. No actual text should be readable."
        else:
            suggested_prompt = f"Create a minimal abstract image with {prompt_style}. Avoid text or recognizable objects."
            
        # Create enhanced fallback response with improved diagnostics and generation prompts
        return {
            "status": "fallback_mode",
            "timestamp": time.time(),
            "reason": reason,
            "failure_type": failure_type,
            "suggested_resolution": resolution,
            "user_friendly_summary": f"{summary} {quality_note}",
            "suggested_prompt": suggested_prompt,
            "prompt_for_image_generation": {
                "prompt_context": "Image failed automated parsing; fallback prompt generated.",
                "image_description": f"A {img_format} image originally sized at {orig_width}x{orig_height}, resized to {width}x{height}. {summary}",
                "suggested_prompt_for_generation": suggested_prompt,
                "style_hints": {
                    "mood": prompt_tone,
                    "color_palette": color_palette,
                    "format": format_desc,
                    "visual_density": "low",
                    "text_inclusion": "none"
                }
            },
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
    # Handle cases where data is missing or None
    if not text_data or not object_data:
        logging.warning("Missing text_data or object_data in fallback check")
        return True
        
    # Check for errors in processing
    object_error = "error" in object_data
    text_error = "error" in text_data
    
    # Check for empty text extraction with more thorough validation
    has_detected_text = False
    if "detected_text" in text_data and isinstance(text_data["detected_text"], list):
        # Filter out empty text blocks
        valid_text_blocks = [block for block in text_data["detected_text"] 
                            if block.get("text", "").strip()]
        has_detected_text = len(valid_text_blocks) > 0
    
    no_text = not has_detected_text
    
    # Check for meaningful text content (more sophisticated than just character count)
    minimal_text = False
    low_confidence_text = False
    
    if has_detected_text:
        # Calculate total meaningful content
        total_chars = sum(len(block.get("text", "").strip()) for block in text_data["detected_text"])
        minimal_text = 0 < total_chars < 15  # Slightly higher threshold
        
        # Check confidence scores if available
        if all("confidence" in block for block in text_data["detected_text"]):
            avg_confidence = sum(block.get("confidence", 0) for block in text_data["detected_text"]) / len(text_data["detected_text"])
            low_confidence_text = avg_confidence < 0.4  # Low confidence threshold
    
    # Check for empty or low-confidence object detection
    no_objects = object_data.get("count", 0) == 0
    low_confidence_objects = False
    
    if "items" in object_data and isinstance(object_data["items"], list) and object_data["items"]:
        # Check if all objects have very low confidence
        confidences = [item.get("confidence", 0) for item in object_data["items"]]
        if confidences:
            avg_confidence = sum(confidences) / len(confidences)
            low_confidence_objects = avg_confidence < 0.3
    
    # Check image type with more nuanced detection
    image_type = object_data.get("image_type", "unknown").lower()
    is_document = "document" in image_type
    is_portrait = "portrait" in image_type
    is_unknown_type = image_type in ["unknown", ""]
    
    # Use fallback for completely blank or corrupt images
    corrupt_image = object_data.get("corrupt", False) or text_data.get("corrupt", False)
    
    # Integrate all signals for more intelligent fallback decision
    # Use fallback if:
    # 1. Both text and object detection failed completely
    # 2. There was an error in object detection and no text or minimal text found
    # 3. It's classified as a document but no text was found (documents should have text)
    # 4. There were explicit errors in both modules
    # 5. The image is corrupt or reported as unprocessable
    # 6. Unknown image type with no objects and no text (completely blank or unrecognizable)
    # 7. Very low confidence in both text and objects (likely garbage results)
    return (
        (no_text and no_objects) or 
        (object_error and (no_text or minimal_text)) or
        (is_document and no_text) or
        (text_error and object_error) or
        corrupt_image or
        (is_unknown_type and no_objects and no_text) or
        (low_confidence_text and low_confidence_objects)
    )