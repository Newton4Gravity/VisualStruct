import cv2
import numpy as np
import logging
from PIL import Image

# Use OpenCV's built-in object detection capabilities
# Note: We're using DNN-based detection as a simpler alternative to cvlib+YOLOv3

def detect_objects(image_path_or_object):
    """
    Detect objects in an image using OpenCV DNN and COCO dataset
    
    Args:
        image_path_or_object: Path to the image file or PIL Image object
        
    Returns:
        dict: Dictionary containing detected objects and metadata
    """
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
        
        # Load pre-trained model and configuration
        try:
            net = cv2.dnn.readNetFromCaffe(
                'models/MobileNetSSD_deploy.prototxt',
                'models/MobileNetSSD_deploy.caffemodel'
            )
        except Exception as e:
            logging.warning(f"Could not load model files: {str(e)}")
            return detect_objects_fallback(image_path_or_object)
        
        # COCO dataset class names
        CLASSES = ["background", "person", "bicycle", "car", "motorcycle", 
                   "airplane", "bus", "train", "truck", "boat", "traffic light", 
                   "fire hydrant", "street sign", "stop sign", "parking meter", 
                   "bench", "bird", "cat", "dog", "horse", "sheep", "cow", 
                   "elephant", "bear", "zebra", "giraffe", "hat", "backpack", 
                   "umbrella", "shoe", "eye glasses", "handbag", "tie", "suitcase", 
                   "frisbee", "skis", "snowboard", "sports ball", "kite", 
                   "baseball bat", "baseball glove", "skateboard", "surfboard", 
                   "tennis racket", "bottle", "plate", "wine glass", "cup", 
                   "fork", "knife", "spoon", "bowl", "banana", "apple", "sandwich", 
                   "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", 
                   "cake", "chair", "couch", "potted plant", "bed", "mirror", 
                   "dining table", "window", "desk", "toilet", "door", "tv", 
                   "laptop", "mouse", "remote", "keyboard", "cell phone", "microwave", 
                   "oven", "toaster", "sink", "refrigerator", "blender", "book", 
                   "clock", "vase", "scissors", "teddy bear", "hair drier", "toothbrush"]
        
        # Create a blob from the image
        blob = cv2.dnn.blobFromImage(cv2.resize(img, (300, 300)), 0.007843, (300, 300), 127.5)
        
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
        for i in range(detections.shape[2]):
            confidence = detections[0, 0, i, 2]
            
            # Filter weak detections
            if confidence > 0.5:
                # Get the class label ID
                class_id = int(detections[0, 0, i, 1])
                
                # Get the coordinates of the bounding box
                box = detections[0, 0, i, 3:7] * np.array([width, height, width, height])
                (startX, startY, endX, endY) = box.astype("int")
                
                # Add detection details to the lists
                label = CLASSES[class_id]
                labels.append(label)
                confidences.append(float(confidence))
                boxes.append([startX, startY, endX, endY])
        
        # Determine image type based on detected objects
        image_type = "scene"  # Default
        if "person" in labels:
            person_count = labels.count("person")
            person_confidences = [confidences[i] for i, label in enumerate(labels) if label == "person"]
            avg_person_confidence = sum(person_confidences) / len(person_confidences) if person_confidences else 0
            
            if person_count == 1 and avg_person_confidence > 0.7:
                image_type = "portrait"
            elif person_count > 0:
                image_type = "scene with people"
                
        if not labels:
            # Check if likely a document (e.g., predominantly white/light background)
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            white_pixels = np.sum(gray > 200)
            total_pixels = gray.size
            white_ratio = white_pixels / total_pixels
            
            if white_ratio > 0.7:
                image_type = "document"
        
        # Create the result object
        result = {
            "count": len(labels),
            "items": [
                {"label": labels[i], "confidence": confidences[i], "box": boxes[i]} 
                for i in range(len(labels))
            ],
            "image_type": image_type,
            "dominant_objects": _get_dominant_objects(labels, confidences)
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
        
        # Check if likely a portrait (face detection)
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)
        
        # Determine image type
        image_type = "scene"  # Default
        if white_ratio > 0.7:
            image_type = "document"
        elif len(faces) > 0:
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