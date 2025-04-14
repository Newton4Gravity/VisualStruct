import json
from datetime import datetime

def log_event(event: str):
    """
    Log an event to the setup_log.json file
    
    Args:
        event (str): The event to log
    """
    try:
        with open("logs/setup_log.json", "r+") as file:
            data = json.load(file)
            data["log"].append({
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "event": event
            })
            file.seek(0)
            json.dump(data, file, indent=2)
            file.truncate()
    except Exception as e:
        print(f"Error logging event: {e}")

def generate_scene_description(image_type, object_results):
    """
    Generate a description of the scene based on detected objects
    
    Args:
        image_type (str): Type of image (portrait, document, scene)
        object_results (dict): Results from object detection
        
    Returns:
        str: Description of the scene
    """
    try:
        detected_objects = object_results.get("detected_objects", [])
        
        if not detected_objects:
            if image_type == "portrait":
                return "A portrait image with no clearly detected subjects."
            elif image_type == "scene":
                return "A scene image with no clearly distinguishable objects."
            else:
                return "A document with no clearly identified elements."
        
        # Count object types
        object_types = {}
        for obj in detected_objects:
            obj_type = obj.get("type", obj.get("label", "unknown"))
            object_types[obj_type] = object_types.get(obj_type, 0) + 1
        
        # Generate description based on image type
        if image_type == "portrait":
            # More reliable person count calculation
            # When both face and person detections exist, we need to be more conservative
            face_count = object_types.get("face", 0)
            person_count = object_types.get("person", 0)
            
            # For portraits: validate face detections by checking size and position
            if face_count > 1:
                # Get face detections
                face_detections = [obj for obj in detected_objects if obj.get("type") == "face"]
                
                # Filter out likely false detections by requiring minimum confidence
                valid_faces = [face for face in face_detections if face.get("confidence", 0) > 0.6]
                
                # Count faces that appear to be the primary subject (larger, centered)
                large_centered_faces = 0
                for face in valid_faces:
                    # Check if the face is reasonably large and centered
                    bbox = face.get("bbox", [0, 0, 0, 0])
                    if len(bbox) == 4:
                        width = bbox[2] - bbox[0]
                        height = bbox[3] - bbox[1]
                        center_x = bbox[0] + width/2
                        center_y = bbox[1] + height/2
                        
                        # Face must be at least 5% of image area and near center
                        if width * height > 0.05 and \
                           center_x > 0.25 and center_x < 0.75 and \
                           center_y > 0.25 and center_y < 0.75:
                            large_centered_faces += 1
                
                # Update face count based on validation
                if large_centered_faces > 0:
                    face_count = large_centered_faces
            
            # Check for facial attributes
            has_glasses = any(obj.get("attributes", {}).get("glasses", False) for obj in detected_objects if obj.get("type") == "face")
            
            # For single-person portraits, ensure we don't over-count
            if (face_count == 1 or person_count == 1):
                # If either is 1, it's most likely a single person portrait
                description = "A portrait of one person"
                if has_glasses:
                    description += " wearing glasses"
                description += "."
            elif face_count > 1 and person_count > 0:
                # Multiple faces detected - be conservative in description
                description = f"A portrait showing {face_count} people"
                if has_glasses:
                    description += ", some wearing glasses"
                description += "."
            elif face_count > 1:
                description = f"A portrait showing {face_count} faces"
                if has_glasses:
                    description += " with glasses"
                description += "."
            elif person_count > 1:
                description = f"A portrait containing {person_count} people."
            else:
                description = "A portrait-style image."
                
        elif image_type == "scene":
            # Check for key scene elements
            has_sky = any(obj.get("type") == "sky" for obj in detected_objects)
            has_ground = any(obj.get("type") == "ground" for obj in detected_objects)
            
            # Count significant shapes that might be objects/buildings
            rectangle_count = object_types.get("rectangle", 0)
            complex_count = object_types.get("complex", 0)
            
            if has_sky and has_ground:
                description = "An outdoor scene with sky and terrain"
                if rectangle_count > 0:
                    description += f", containing {rectangle_count} rectangular objects that may be buildings or structures"
                description += "."
            elif has_sky:
                description = "A scene featuring the sky"
                if complex_count > 0 or rectangle_count > 0:
                    description += f" and {complex_count + rectangle_count} potential objects"
                description += "."
            elif has_ground:
                description = "A ground-level scene"
                if complex_count > 0 or rectangle_count > 0:
                    description += f" with {complex_count + rectangle_count} visible objects"
                description += "."
            else:
                # Generic scene description based on detected shapes
                total_objects = sum(object_types.values())
                description = f"A scene containing approximately {total_objects} distinguishable elements or objects."
                
        else:  # Document
            # Count shape types that might indicate document elements
            rectangle_count = object_types.get("rectangle", 0)
            square_count = object_types.get("square", 0)
            
            if rectangle_count > 0 or square_count > 0:
                description = f"A document with {rectangle_count + square_count} structured elements"
                if rectangle_count > 3 and square_count > 0:
                    description += ", possibly containing tables or forms"
                description += "."
            else:
                # Generic document description
                total_objects = sum(object_types.values())
                description = f"A document with {total_objects} distinguishable elements."
        
        log_event(f"Scene description generated for {image_type}")
        return description
    
    except Exception as e:
        log_event(f"Error generating scene description: {str(e)}")
        return f"Image analysis completed with {len(object_results.get('detected_objects', []))} objects detected."