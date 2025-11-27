from fastapi import FastAPI, File, UploadFile, Form, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import cv2
import numpy as np
from PIL import Image
import io
import base64
import json
import os
import asyncio
import sys

# Try to import torch with error handling
try:
    import torch
    import segmentation_models_pytorch as smp
    TORCH_AVAILABLE = True
except (OSError, ImportError) as e:
    print(f"WARNING: PyTorch failed to load: {e}")
    print("The server will start but model inference will not be available.")
    print("To fix: Install Visual C++ Redistributables or reinstall PyTorch.")
    TORCH_AVAILABLE = False
    torch = None
    smp = None

app = FastAPI()

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:8080",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:8080",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize model variables
device = None
model = None
MODEL_PATH = "models/unet_best.pth"

# Load the U-Net model if PyTorch is available
if TORCH_AVAILABLE:
    try:
        # Determine device
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
        # Load the U-Net model
        model = smp.Unet(
            encoder_name="resnet34",
            encoder_weights=None,
            in_channels=3,
            classes=1,
        )
        model.load_state_dict(torch.load(MODEL_PATH, map_location=device))
        model.to(device)
        model.eval() # Set model to evaluation mode
        
        print(f"Model loaded successfully on {device}")
    except Exception as e:
        print(f"Error loading model: {e}")
        model = None
        TORCH_AVAILABLE = False
else:
    print("PyTorch is not available. Model cannot be loaded.")

@app.get("/")
def read_root():
    return {
        "message": "Water Boundary Detector API",
        "status": "ready" if model is not None else "error",
        "torch_available": TORCH_AVAILABLE
    }

@app.post("/api/process")
async def process_image(
    file: UploadFile = File(...),
    threshold: float = Form(0.5),
    min_area: int = Form(100)
):
    # Check if model is available
    if model is None or not TORCH_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Model is not available. PyTorch failed to load. Please check the installation."
        )
    
    # Read image file
    contents = await file.read()
    image = Image.open(io.BytesIO(contents)).convert("RGB")
    original_size = image.size  # (width, height)

    # Preprocess image (resize to 512x512 as per notebook)
    input_image = image.resize((512, 512))
    input_image = np.array(input_image) / 255.0 # Normalize to [0, 1]
    input_image = input_image.transpose(2, 0, 1) # Change to C, H, W
    input_tensor = torch.from_numpy(input_image).float().unsqueeze(0).to(device) # Add batch dimension and move to device

    with torch.no_grad():
        output = model(input_tensor)
    
    # Apply sigmoid and convert to numpy array
    probability_mask = torch.sigmoid(output).squeeze().cpu().numpy()
    binary_mask = (probability_mask > threshold).astype(np.uint8) * 255 # Convert to 0 or 255
    # Resize binary mask back to original size (cv2.resize expects (width, height))
    resized_mask = cv2.resize(binary_mask, original_size, interpolation=cv2.INTER_NEAREST)

    # Find contours
    contours, _ = cv2.findContours(resized_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    # Filter contours by min_area
    filtered_contours = [cnt for cnt in contours if cv2.contourArea(cnt) > min_area]

    # Create mask image (grayscale)
    # Note: original_size is (width, height) from PIL, but np.zeros expects (height, width)
    mask_image_np = np.zeros((original_size[1], original_size[0]), dtype=np.uint8)
    cv2.drawContours(mask_image_np, filtered_contours, -1, 255, cv2.FILLED)
    mask_image_pil = Image.fromarray(mask_image_np)

    # Create overlay image (draw contours on original image)
    overlay_image_np = np.array(image.copy())
    cv2.drawContours(overlay_image_np, filtered_contours, -1, (0, 255, 0), 2) # Green contours
    overlay_image_pil = Image.fromarray(overlay_image_np)

    # Convert mask image to base64
    mask_buffer = io.BytesIO()
    mask_image_pil.save(mask_buffer, format="PNG")
    mask_base64 = base64.b64encode(mask_buffer.getvalue()).decode("utf-8")

    # Convert overlay image to base64
    overlay_buffer = io.BytesIO()
    overlay_image_pil.save(overlay_buffer, format="PNG")
    overlay_base64 = base64.b64encode(overlay_buffer.getvalue()).decode("utf-8")

    # Generate GeoJSON
    geojson_features = []
    for i, contour in enumerate(filtered_contours):
        # Reshape contour to (N, 2) and convert to list of lists
        # GeoJSON coordinates are [longitude, latitude], which corresponds to [x, y]
        # OpenCV contours are typically (x, y)
        coordinates = contour.squeeze().tolist()
        if len(coordinates) > 2: # A polygon needs at least 3 points
            # Ensure the polygon is closed (first and last point are the same)
            if coordinates[0] != coordinates[-1]:
                coordinates.append(coordinates[0])
            
            geojson_features.append({
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [coordinates] # GeoJSON expects an array of rings
                },
                "properties": {
                    "id": i,
                    "area": cv2.contourArea(contour)
                }
            })
    
    geojson_data = {
        "type": "FeatureCollection",
        "features": geojson_features
    }

    return JSONResponse(content={
        "mask_image": mask_base64,
        "overlay_image": overlay_base64,
        "polygon_count": len(filtered_contours),
        "geojson": geojson_data
    })
