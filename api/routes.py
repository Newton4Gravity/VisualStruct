from fastapi import APIRouter, File, UploadFile
from fastapi.responses import JSONResponse
from PIL import Image, ImageOps
import io

router = APIRouter()

MAX_RESOLUTION = (2048, 2048)
MAX_SIZE_MB = 30

def extract_text(image):
    # Placeholder
    return {"detected_text": [], "text_summary": ""}

def detect_objects(image):
    # Placeholder
    return {"detected_objects": [], "count": 0, "image_type": "scene"}

def format_output(image, text_data, object_data):
    return {
        "metadata": {
            "format": "JPEG",
            "height": image.height,
            "width": image.width
        },
        "summary": {
            "description": "Enhanced image analysis",
            "is_text_heavy": bool(text_data["detected_text"]),
            "is_visual_heavy": bool(object_data["count"] > 0),
        },
        "text_content": text_data,
        "visual_content": object_data,
    }

@router.post("/upload/")
async def upload(file: UploadFile = File(...)):
    try:
        image_bytes = await file.read()

        if len(image_bytes) > MAX_SIZE_MB * 1024 * 1024:
            return JSONResponse(
                status_code=413,
                content={"error": f"File exceeds max size of {MAX_SIZE_MB}MB"}
            )

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        image = ImageOps.exif_transpose(image)
        image.thumbnail(MAX_RESOLUTION)

        text_data = extract_text(image)
        object_data = detect_objects(image)
        structured = format_output(image, text_data, object_data)

        return JSONResponse(content=structured)

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": "Processing failed", "detail": str(e)}
        )
