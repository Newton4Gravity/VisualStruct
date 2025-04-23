import cv2
import numpy as np
import logging
import os
from PIL import Image
import io

# Try to import torch for better cross-platform compatibility
try:
    import torch
    import torchvision
    from torchvision import models, transforms
    TORCH_AVAILABLE = True
    logging.info("PyTorch is available for object detection")
except ImportError:
    TORCH_AVAILABLE = False
    logging.warning("PyTorch not available, falling back to OpenCV")

# Path to save model
MODEL_DIR = os.path.join(os.path.dirname(__file__), 'models')
os.makedirs(MODEL_DIR, exist_ok=True)

# COCO class names
COCO_INSTANCE_CATEGORY_NAMES = [
    '__background__', 'person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus',
    'train', 'truck', 'boat', 'traffic light', 'fire hydrant', 'N/A', 'stop sign',
    'parking meter', 'bench', 'bird', 'cat', 'dog', 'horse', 'sheep', 'cow',
    'elephant', 'bear', 'zebra', 'giraffe', 'N/A', 'backpack', 'umbrella', 'N/A', 'N/A',
    'handbag', 'tie', 'suitcase', 'frisbee', 'skis', 'snowboard', 'sports ball',
    'kite', 'baseball bat', 'baseball glove', 'skateboard', 'surfboard', 'tennis racket',
    'bottle', 'N/A', 'wine glass', 'cup', 'fork', 'knife', 'spoon', 'bowl',
    'banana', 'apple', 'sandwich', 'orange', 'broccoli', 'carrot', 'hot dog', 'pizza',
    'donut', 'cake', 'chair', 'couch', 'potted plant', 'bed', 'N/A', 'dining table',
    'N/A', 'N/A', 'toilet', 'N/A', 'tv', 'laptop', 'mouse', 'remote', 'keyboard', 'cell phone',
    'microwave', 'oven', 'toaster', 'sink', 'refrigerator', 'N/A', 'book',
    'clock', 'vase', 'scissors', 'teddy bear', 'hair drier', 'toothbrush'
]

def detect_objects(image_path_or_object):
    """
    Detect objects in an image using PyTorch or OpenCV
    
    Args:
        image_path_or_object: Path to the image file or PIL Image object
        
    Returns:
        dict: Dictionary containing detected objects and metadata
    """
    # First try PyTorch-based detection for better compatibility
    if TORCH_AVAILABLE:
        try:
            return detect_objects_torch(image_path_or_object)
        except Exception as e:
            logging.error(f"PyTorch detection failed: {str(e)}")
            # Fall back to OpenCV
    
    # Fall back to OpenCV-based detection
    try:
        # Convert PIL Image to OpenCV format if needed
        if isinstance(image_path_or_object, str):
            # Load image from path
            img = cv2.imread(image_path_or_object)
        else:
            # Convert PIL image to OpenCV format
            pil_image = image_path_or_object
            img = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
        
        # Get image dimensions
        height, width = img.shape[:2]
        
        # Try to use ONNX model first (better compatibility)
        model_path = os.path.join(MODEL_DIR, 'ssd_mobilenet.onnx')
        if os.path.exists(model_path):
            try:
                net = cv2.dnn.readNetFromONNX(model_path)
                logging.info("Using ONNX model for object detection")
            except Exception as e:
                logging.warning(f"Could not load ONNX model: {str(e)}")
                return detect_objects_fallback(image_path_or_object)
        else:
            # Try Caffe model as fallback
            try:
                prototxt_path = os.path.join(MODEL_DIR, 'MobileNetSSD_deploy.prototxt')
                model_path = os.path.join(MODEL_DIR, 'MobileNetSSD_deploy.caffemodel')
                
                if os.path.exists(prototxt_path) and os.path.exists(model_path):
                    net = cv2.dnn.readNetFromCaffe(prototxt_path, model_path)
                    logging.info("Using Caffe model for object detection")
                else:
                    logging.warning("Model files not found")
                    return detect_objects_fallback(image_path_or_object)
            except Exception as e:
                logging.warning(f"Could not load model files: {str(e)}")
                return detect_objects_fallback(image_path_or_object)
        
        # Create a blob from the image - use smaller size for better performance
        blob = cv2.dnn.blobFromImage(
            cv2.resize(img, (300, 300)), 
            0.007843, 
            (300, 300), 
            127.5
        )
        
        # Set the input to the network
        net.setInput(blob)
        
        # Run forward pass to get output of the output layers
        try:
            detections = net.forward()
        except Exception as fwd_error:
            logging.error(f"Error during network forward pass: {str(fwd_error)}")
            return detect_objects_fallback(image_path_or_object)
        
        # Initialize lists to store detection results
        labels = []
        confidences = []
        boxes = []
        
        # Process each detection
        detection_threshold = 0.5
        for i in range(detections.shape[2]):
            confidence = detections[0, 0, i, 2]
            
            # Filter weak detections
            if confidence > detection_threshold:
                # Get the class label ID
                class_id = int(detections[0, 0, i, 1])
                
                # Check if class_id is valid
                if class_id < len(COCO_INSTANCE_CATEGORY_NAMES):
                    # Get the coordinates of the bounding box
                    box = detections[0, 0, i, 3:7] * np.array([width, height, width, height])
                    (startX, startY, endX, endY) = box.astype("int")
                    
                    # Add detection details to the lists
                    label = COCO_INSTANCE_CATEGORY_NAMES[class_id]
                    if label != 'N/A':  # Skip undefined classes
                        labels.append(label)
                        confidences.append(float(confidence))
                        # Store bbox in standard format [x1, y1, x2, y2] with fixed boundaries
                        startX = max(0, startX)
                        startY = max(0, startY)
                        endX = min(width, endX)
                        endY = min(height, endY)
                        boxes.append({
                            "bbox": [int(startX), int(startY), int(endX), int(endY)],
                            "confidence": float(confidence),
                            "label": label
                        })
        
        # If no objects detected, use fallback analysis for image type
        if not labels:
            fallback = detect_objects_fallback(image_path_or_object)
            image_type = fallback["image_type"]
        else:
            # Determine image type based on detected objects
            image_type = determine_image_type(labels, confidences, img)
        
        # Create the result object with standardized format
        result = {
            "count": len(labels),
            "items": boxes,  # boxes now contains all necessary data in standard format
            "image_type": image_type,
            "dominant_objects": _get_dominant_objects(labels, confidences),
            "object_regions": boxes  # Explicit region information for visualization
        }
        
        return result
        
    except Exception as e:
        logging.error(f"Error in object detection: {str(e)}")
        return {
            "count": 0,
            "items": [],
            "image_type": "unknown",
            "error": str(e)
        }

def _get_dominant_objects(labels, confidences, threshold=0.7):
    """Get the dominant objects based on frequency and confidence"""
    objects = {}
    for i, label in enumerate(labels):
        if confidences[i] > threshold:
            objects[label] = objects.get(label, 0) + 1
            
    # Sort by count (most frequent first)
    sorted_objects = sorted(objects.items(), key=lambda x: x[1], reverse=True)
    return [item[0] for item in sorted_objects[:3]]  # Return top 3 most frequent objects

def determine_image_type(labels, confidences, img=None):
    """
    Determine the type of image based on detected objects and image properties
    Enhanced to better detect portrait images.
    
    Args:
        labels: List of detected object labels
        confidences: List of detection confidences
        img: OpenCV image (optional)
    
    Returns:
        str: Image type classification (document, portrait, scene)
    """
    # Default type
    image_type = "scene"
    
    # Check for portrait - improved detection considering both single and multiple person scenarios
    if "person" in labels:
        person_count = labels.count("person")
        person_confidences = [confidences[i] for i, label in enumerate(labels) if label == "person"]
        avg_person_confidence = sum(person_confidences) / len(person_confidences) if person_confidences else 0
        max_person_confidence = max(person_confidences) if person_confidences else 0
        
        # Get a dictionary of all labels and their counts
        label_counts = {}
        for label in labels:
            label_counts[label] = label_counts.get(label, 0) + 1
            
        # Count the number of non-person objects
        non_person_objects = sum(label_counts.get(label, 0) for label in label_counts if label != "person")
        
        # Identify portrait with enhanced rules:
        # 1. Single person with decent confidence (reduced threshold)
        # 2. Multiple people but one dominant person with high confidence
        # 3. Consider face-only portraits where we might miss the person detection
        if (person_count == 1 and avg_person_confidence > 0.6) or \
           (person_count >= 1 and max_person_confidence > 0.85 and non_person_objects < 3) or \
           (person_count >= 1 and "face" in " ".join(labels).lower()):
            image_type = "portrait"
        elif person_count > 0:
            image_type = "scene with people"
            
        # If image is provided, do additional portrait check
        if img is not None and image_type != "portrait" and person_count > 0:
            try:
                # Additional portrait detection: check if a large face is present
                h, w = img.shape[:2] if hasattr(img, 'shape') else (img.height, img.width)
                img_area = h * w
                
                # If we have a face detection model, we could use it here
                # For now, use a heuristic:
                # If a person occupies a significant portion of the image, it's likely a portrait
                for i, label in enumerate(labels):
                    if label == "person" and confidences[i] > 0.5:
                        # This is a basic heuristic and could be improved with actual face detection
                        if img_area > 0 and img_area < (w * h * 3):  # Not an extreme panoramic ratio
                            image_type = "portrait"
                            break
            except Exception as e:
                logging.warning(f"Additional portrait detection failed: {e}")
    
    # If we have the image and no objects detected, check if it looks like a document
    if img is not None and len(labels) == 0:
        try:
            # Check if likely a document (e.g., predominantly white/light background)
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            white_pixels = np.sum(gray > 200)
            total_pixels = gray.size
            white_ratio = white_pixels / total_pixels
            
            if white_ratio > 0.7:
                image_type = "document"
                
            # Check for text-like content (horizontal lines of consistent height)
            edges = cv2.Canny(gray, 50, 150)
            lines = cv2.HoughLinesP(edges, 1, np.pi/180, 100, minLineLength=100, maxLineGap=20)
            if lines is not None and len(lines) > 10:
                horizontal_lines = 0
                for line in lines:
                    x1, y1, x2, y2 = line[0]
                    angle = abs(np.arctan2(y2 - y1, x2 - x1) * 180 / np.pi)
                    if angle < 10 or angle > 170:  # Nearly horizontal
                        horizontal_lines += 1
                
                if horizontal_lines > 5:
                    image_type = "document"
        except Exception as e:
            logging.error(f"Error in document detection: {str(e)}")
    
    return image_type

def detect_objects_torch(image_path_or_object):
    """
    Detect objects in an image using PyTorch models
    
    Args:
        image_path_or_object: Path to the image file or PIL Image object
        
    Returns:
        dict: Dictionary containing detected objects and metadata
    """
    try:
        # Handle both PIL image and path
        if isinstance(image_path_or_object, str):
            pil_image = Image.open(image_path_or_object).convert('RGB')
        else:
            pil_image = image_path_or_object.convert('RGB')
        
        # Define transformation
        transform = transforms.Compose([
            transforms.ToTensor(),
        ])
        
        # Transform the image
        img_tensor = transform(pil_image)
        
        # Load model
        model = torchvision.models.detection.fasterrcnn_resnet50_fpn(pretrained=True)
        model.eval()
        
        # Get predictions
        with torch.no_grad():
            predictions = model([img_tensor])[0]
        
        # Extract results
        boxes = predictions['boxes'].cpu().numpy()
        labels = predictions['labels'].cpu().numpy()
        scores = predictions['scores'].cpu().numpy()
        
        # Filter results by score
        threshold = 0.5
        keep = scores > threshold
        
        filtered_boxes = boxes[keep].astype(int)
        filtered_labels = labels[keep]
        filtered_scores = scores[keep]
        
        # Convert to output format
        result_labels = []
        result_confidences = []
        result_boxes = []
        
        for i in range(len(filtered_labels)):
            label_idx = filtered_labels[i]
            if label_idx < len(COCO_INSTANCE_CATEGORY_NAMES):
                label = COCO_INSTANCE_CATEGORY_NAMES[label_idx]
                if label != 'N/A':  # Skip undefined classes
                    result_labels.append(label)
                    result_confidences.append(float(filtered_scores[i]))
                    # Convert box format to standardized dictionary format
                    x1, y1, x2, y2 = filtered_boxes[i]
                    # Ensure coordinates are within image bounds
                    img_width, img_height = pil_image.size
                    x1 = max(0, int(x1))
                    y1 = max(0, int(y1))
                    x2 = min(img_width, int(x2))
                    y2 = min(img_height, int(y2))
                    result_boxes.append({
                        "bbox": [x1, y1, x2, y2],
                        "confidence": float(filtered_scores[i]),
                        "label": label
                    })
        
        # Determine image type based on detected objects
        # Convert PIL to numpy for analysis if needed
        np_image = np.array(pil_image)
        image_type = determine_image_type(result_labels, result_confidences, 
                                         cv2.cvtColor(np_image, cv2.COLOR_RGB2BGR))
        
        # Create the result object with standardized format
        result = {
            "count": len(result_labels),
            "items": result_boxes,  # result_boxes now contains all necessary data in standard format
            "image_type": image_type,
            "dominant_objects": _get_dominant_objects(result_labels, result_confidences),
            "object_regions": result_boxes  # Explicit region information for visualization
        }
        
        return result
        
    except Exception as e:
        logging.error(f"Error in PyTorch object detection: {str(e)}")
        # Fall back to OpenCV
        return detect_objects_fallback(image_path_or_object)

def detect_objects_fallback(image_path_or_object):
    """
    A simplified fallback object detection when models aren't available
    
    Args:
        image_path_or_object: Path to the image file or PIL Image object
        
    Returns:
        dict: Dictionary containing basic image analysis
    """
    try:
        # Convert to OpenCV format
        if isinstance(image_path_or_object, str):
            img = cv2.imread(image_path_or_object)
        else:
            pil_image = image_path_or_object
            img = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
        
        # Basic image analysis
        height, width = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Check if likely a document (predominantly white)
        white_pixels = np.sum(gray > 200)
        total_pixels = gray.size
        white_ratio = white_pixels / total_pixels
        
        # Enhanced portrait detection with better face detection and heuristics
        faces = []
        try:
            # Try to load the improved frontal face detector
            face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
            # Use more aggressive parameters for better face detection
            faces = face_cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=4, minSize=(30, 30))
            
            # If no faces found with primary detector, try alternate detector
            if len(faces) == 0:
                alt_face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_alt.xml')
                if alt_face_cascade.empty() == False:
                    faces = alt_face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=3, minSize=(20, 20))
        except Exception as face_error:
            logging.error(f"Face detection failed: {str(face_error)}")
        
        # Calculate additional image features
        img_area = height * width
        
        # Add human body detection heuristics
        has_portrait_lighting = False
        try:
            # Check for portrait-like lighting conditions (center brightness, edge darkness)
            # Create a blurred version of the image
            blurred = cv2.GaussianBlur(gray, (51, 51), 0)
            
            # Get center region
            center_y, center_x = height//2, width//2
            center_window = 100
            
            # Calculate average brightness in center vs edges
            if height > 200 and width > 200:  # Make sure image is large enough
                center_brightness = np.mean(blurred[
                    max(0, center_y-center_window):min(height, center_y+center_window), 
                    max(0, center_x-center_window):min(width, center_x+center_window)
                ])
                
                # Edge regions
                edge_brightness = (
                    np.mean(blurred[:height//4, :]) +  # Top
                    np.mean(blurred[3*height//4:, :]) +  # Bottom
                    np.mean(blurred[:, :width//4]) +  # Left
                    np.mean(blurred[:, 3*width//4:])  # Right
                ) / 4
                
                # Portrait photos often have brighter center, darker edges
                has_portrait_lighting = center_brightness > (edge_brightness * 1.25)
        except Exception as light_error:
            logging.warning(f"Portrait lighting detection failed: {str(light_error)}")
        
        # Determine image type with enhanced rules
        image_type = "scene"  # Default
        
        if white_ratio > 0.7:
            image_type = "document"
        elif len(faces) > 0:
            # Look at face size relative to image
            for (x, y, w, h) in faces:
                face_area = w * h
                # If face occupies significant portion of image, it's a portrait
                if face_area > (img_area * 0.03):  # Lower threshold to 3% of image
                    image_type = "portrait"
                    break
                    
        # Use portrait lighting as additional evidence
        if image_type == "scene" and has_portrait_lighting:
            # This is a secondary signal, used if other methods failed
            image_type = "portrait"
        
        return {
            "count": len(faces),
            "items": [{"label": "face", "confidence": 0.7, "box": [x, y, x+w, y+h]} for (x,y,w,h) in faces],
            "image_type": image_type
        }
        
    except Exception as e:
        logging.error(f"Error in fallback object detection: {str(e)}")
        return {
            "count": 0,
            "items": [],
            "image_type": "unknown",
            "error": str(e)
        }