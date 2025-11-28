from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import cv2
import numpy as np
from PIL import Image
import io
import base64
import json
import math
from pyproj import Transformer

# Try to import QML detector (with heuristic fallback)
try:
    from qml_detector.inference import get_detector
    QML_AVAILABLE = True
    qml_detector = get_detector(model_dir='models', use_heuristic_fallback=True)
    print("Image source detector initialized (QML with heuristic fallback)")
except ImportError as e:
    print(f"WARNING: QML detector not available: {e}")
    print("Auto-detection feature will be disabled.")
    QML_AVAILABLE = False
    qml_detector = None
except Exception as e:
    print(f"WARNING: QML detector failed to load: {e}")
    QML_AVAILABLE = False
    qml_detector = None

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

def validate_georeference_params(params, source):
    """Validate georeferencing parameters based on source type"""
    errors = []
    
    # Common required parameters
    if params.get("latitude") is None or params.get("longitude") is None:
        errors.append("Latitude and longitude are required")
    else:
        try:
            lat = float(params.get("latitude"))
            lon = float(params.get("longitude"))
            if not (-90 <= lat <= 90):
                errors.append("Latitude must be between -90 and 90")
            if not (-180 <= lon <= 180):
                errors.append("Longitude must be between -180 and 180")
        except (ValueError, TypeError):
            errors.append("Latitude and longitude must be valid numbers")
    
    if source == "satellite":
        # GSD or height required
        gsd = params.get("gsd")
        height = params.get("height")
        if not gsd and not height:
            errors.append("Either GSD or height is required for satellite images")
        
        # Heading required
        if params.get("heading") is None:
            errors.append("Heading is required for satellite images")
        else:
            try:
                heading = float(params.get("heading"))
                if not (0 <= heading < 360):
                    errors.append("Heading must be between 0 and 360 degrees")
            except (ValueError, TypeError):
                errors.append("Heading must be a valid number")
    
    elif source in ["drone", "wall_mounted"]:
        # Height required
        if params.get("height") is None:
            errors.append("Height is required")
        else:
            try:
                height = float(params.get("height"))
                if height <= 0:
                    errors.append("Height must be greater than 0")
            except (ValueError, TypeError):
                errors.append("Height must be a valid number")
        
        # FOV required
        if params.get("fov") is None:
            errors.append("FOV is required")
        else:
            try:
                fov = float(params.get("fov"))
                if not (0 < fov < 180):
                    errors.append("FOV must be between 0 and 180 degrees")
            except (ValueError, TypeError):
                errors.append("FOV must be a valid number")
        
        # Pitch required
        if params.get("pitch") is None:
            errors.append("Pitch is required")
        else:
            try:
                pitch = float(params.get("pitch"))
                if not (0 <= pitch <= 90):
                    errors.append("Pitch must be between 0 and 90 degrees")
            except (ValueError, TypeError):
                errors.append("Pitch must be a valid number")
        
        # Heading required
        if params.get("heading") is None:
            errors.append("Heading is required")
        else:
            try:
                heading = float(params.get("heading"))
                if not (0 <= heading < 360):
                    errors.append("Heading must be between 0 and 360 degrees")
            except (ValueError, TypeError):
                errors.append("Heading must be a valid number")
    
    return errors


def georeference_satellite(contours, params, image_size):
    """Georeference contours from satellite imagery"""
    lat = float(params.get("latitude"))
    lon = float(params.get("longitude"))
    heading = float(params.get("heading", 0))
    
    # Get GSD or calculate from height
    gsd = params.get("gsd")
    if gsd:
        mpp = float(gsd)  # meters per pixel
    else:
        height = float(params.get("height", 500))
        # Estimate GSD from height (simplified relation)
        # This assumes a typical satellite sensor configuration
        mpp = height * 0.5 / 512
    
    # Convert heading to radians
    heading_rad = math.radians(heading)
    cos_h = math.cos(heading_rad)
    sin_h = math.sin(heading_rad)
    
    # WGS 84 to Web Mercator transformer
    transformer_to_mercator = Transformer.from_crs('epsg:4326', 'epsg:3857', always_xy=True)
    transformer_to_wgs84 = Transformer.from_crs('epsg:3857', 'epsg:4326', always_xy=True)
    
    # Convert center to mercator
    center_x, center_y = transformer_to_mercator.transform(lon, lat)
    
    # Image center in pixels
    img_center_x = image_size[0] / 2
    img_center_y = image_size[1] / 2
    
    new_contours = []
    for contour in contours:
        new_contour = []
        for point in contour:
            px, py = point[0]
            
            # Calculate offset from center in pixels
            dx_px = px - img_center_x
            dy_px = img_center_y - py  # Flip Y axis (image Y is top-down)
            
            # Rotate offset by heading
            # Rotation matrix for counter-clockwise rotation
            dx_rot = dx_px * cos_h - dy_px * sin_h
            dy_rot = dx_px * sin_h + dy_px * cos_h
            
            # Convert to meters
            dx_m = dx_rot * mpp
            dy_m = dy_rot * mpp
            
            # Apply to mercator coordinates
            nx = center_x + dx_m
            ny = center_y + dy_m
            
            # Convert back to WGS 84
            nlon, nlat = transformer_to_wgs84.transform(nx, ny)
            new_contour.append([nlon, nlat])
        new_contours.append(new_contour)
    
    return new_contours


def georeference_drone(contours, params, image_size):
    """Georeference contours from drone/aerial imagery using photogrammetry"""
    lat = float(params.get("latitude"))
    lon = float(params.get("longitude"))
    height = float(params.get("height"))
    fov_deg = float(params.get("fov"))
    fov_type = params.get("fovType", "horizontal")
    pitch_deg = float(params.get("pitch"))
    heading_deg = float(params.get("heading", 0))
    roll_deg = float(params.get("roll", 0))
    
    # Convert angles to radians
    pitch_rad = math.radians(pitch_deg)
    heading_rad = math.radians(heading_deg)
    roll_rad = math.radians(roll_deg)
    fov_rad = math.radians(fov_deg)
    
    # Image dimensions
    img_width = image_size[0]
    img_height = image_size[1]
    img_center_x = img_width / 2
    img_center_y = img_height / 2
    
    # Calculate focal length equivalent from FOV
    if fov_type == "horizontal":
        focal_length_px = (img_width / 2) / math.tan(fov_rad / 2)
    else:  # vertical
        focal_length_px = (img_height / 2) / math.tan(fov_rad / 2)
    
    # WGS 84 to Web Mercator transformer
    transformer_to_mercator = Transformer.from_crs('epsg:4326', 'epsg:3857', always_xy=True)
    transformer_to_wgs84 = Transformer.from_crs('epsg:3857', 'epsg:4326', always_xy=True)
    
    # Convert camera position to mercator
    cam_x, cam_y = transformer_to_mercator.transform(lon, lat)
    
    # Camera orientation vectors (in camera coordinate system)
    # Camera looks down the Z axis, X is right, Y is up
    # We need to transform pixel coordinates to ground coordinates
    
    new_contours = []
    for contour in contours:
        new_contour = []
        for point in contour:
            px, py = point[0]
            
            # Convert pixel to normalized camera coordinates
            # Origin at image center, X right, Y up
            x_norm = (px - img_center_x) / focal_length_px
            y_norm = (img_center_y - py) / focal_length_px  # Flip Y
            
            # Camera ray direction in camera frame (before rotations)
            # Z = 1 (forward), X and Y from normalized coordinates
            ray_cam = np.array([x_norm, y_norm, 1.0])
            ray_cam = ray_cam / np.linalg.norm(ray_cam)
            
            # Apply rotations: pitch (around X), roll (around Z), heading (around vertical Z in world)
            # Camera coordinate system: X=right, Y=down, Z=forward
            # World coordinate system: X=east, Y=north, Z=up
            # Rotation order: pitch -> roll -> heading
            cos_p = math.cos(pitch_rad)
            sin_p = math.sin(pitch_rad)
            cos_r = math.cos(roll_rad)
            sin_r = math.sin(roll_rad)
            cos_h = math.cos(heading_rad)
            sin_h = math.sin(heading_rad)
            
            # Pitch rotation (around X axis - tilting camera up/down)
            # Positive pitch = camera looks down
            ray_pitched = np.array([
                ray_cam[0],
                ray_cam[1] * cos_p + ray_cam[2] * sin_p,
                -ray_cam[1] * sin_p + ray_cam[2] * cos_p
            ])
            
            # Roll rotation (around Z axis - camera roll)
            ray_rolled = np.array([
                ray_pitched[0] * cos_r - ray_pitched[1] * sin_r,
                ray_pitched[0] * sin_r + ray_pitched[1] * cos_r,
                ray_pitched[2]
            ])
            
            # Transform from camera frame to world frame
            # Camera frame: X=right, Y=down, Z=forward
            # World frame: X=east, Y=north, Z=up
            # First, convert camera frame to intermediate frame where Z is up
            # Camera Y (down) becomes -Z (up), Camera Z (forward) becomes Y (north)
            ray_intermediate = np.array([
                ray_rolled[0],  # X stays X (right/east)
                ray_rolled[2],  # Z becomes Y (forward/north)
                -ray_rolled[1]  # -Y becomes Z (down/up)
            ])
            
            # Heading rotation (around vertical Z axis in world coordinates)
            # This rotates the ray in the horizontal plane (X-Y plane)
            ray_world = np.array([
                ray_intermediate[0] * cos_h - ray_intermediate[1] * sin_h,
                ray_intermediate[0] * sin_h + ray_intermediate[1] * cos_h,
                ray_intermediate[2]
            ])
            
            # Intersect ray with ground plane (Z = 0, camera at height)
            # Ray equation: P = cam_pos + t * ray_world
            # Ground plane: Z = 0 (camera is at height above ground)
            if ray_world[2] < -0.01:  # Ray points downward (with small threshold)
                t = height / abs(ray_world[2])
                # Ground offset in world coordinates (X=east, Y=north)
                ground_offset_east = ray_world[0] * t
                ground_offset_north = ray_world[1] * t
                
                # Apply offset in mercator coordinates
                # Note: Mercator X is east, Y is north
                ground_x = cam_x + ground_offset_east
                ground_y = cam_y + ground_offset_north
                
                # Convert back to WGS 84
                nlon, nlat = transformer_to_wgs84.transform(ground_x, ground_y)
                new_contour.append([nlon, nlat])
            else:
                # Ray points upward or horizontal, project to ground at camera position
                # Use camera position as fallback
                new_contour.append([lon, lat])
        new_contours.append(new_contour)
    
    return new_contours


def georeference_wall_mounted(contours, params, image_size):
    """Georeference contours from wall-mounted camera"""
    # Wall-mounted cameras work similarly to drones but typically have
    # different angle constraints. We'll use the same photogrammetry approach.
    return georeference_drone(contours, params, image_size)


def georeference_contours(contours, params, image_size):
    """Main georeferencing function that routes to appropriate method"""
    source = params.get("imageSource")
    
    # Validate parameters
    validation_errors = validate_georeference_params(params, source)
    if validation_errors:
        # Return pixel coordinates if validation fails
        print(f"Georeferencing validation errors: {validation_errors}")
        return [c.squeeze().tolist() for c in contours]
    
    try:
        if source == "satellite":
            return georeference_satellite(contours, params, image_size)
        elif source == "drone":
            return georeference_drone(contours, params, image_size)
        elif source == "wall_mounted":
            return georeference_wall_mounted(contours, params, image_size)
        else:
            # Unknown source, return pixel coordinates
            return [c.squeeze().tolist() for c in contours]
    except Exception as e:
        # If georeferencing fails, return pixel coordinates
        print(f"Georeferencing error: {e}")
        return [c.squeeze().tolist() for c in contours]


@app.get("/")
def read_root():
    return {
        "message": "Water Boundary Detector API",
        "status": "ready" if model is not None else "error",
        "torch_available": TORCH_AVAILABLE
    }

@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "model_loaded": model is not None,
        "torch_available": TORCH_AVAILABLE,
        "qml_available": QML_AVAILABLE and (qml_detector is not None and qml_detector.is_available() if qml_detector else False),
        "auto_detection_available": QML_AVAILABLE and qml_detector is not None
    }

@app.post("/api/detect-source")
async def detect_image_source(file: UploadFile = File(...)):
    """
    Auto-detect image source type using QML (with heuristic fallback).
    
    Returns:
        - source: detected source type (satellite, drone, wall_mounted)
        - confidence: confidence score
        - probabilities: probability distribution over all classes
        - method: detection method used ('qml' or 'heuristic')
    """
    if not QML_AVAILABLE or qml_detector is None:
        raise HTTPException(
            status_code=503,
            detail="Image source detector is not available."
        )
    
    try:
        # Read image
        contents = await file.read()
        image = Image.open(io.BytesIO(contents)).convert("RGB")
        
        # Detect source (automatically uses heuristics if QML not available)
        result = qml_detector.detect(image)
        
        return JSONResponse(content=result)
    except Exception as e:
        print(f"Error in source detection: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error detecting image source: {str(e)}")

@app.post("/api/process")
async def process_image(
    file: UploadFile = File(...),
    threshold: float = Form(0.5),
    min_area: int = Form(100),
    georeference_params: str = Form(...),
    auto_detect_source: bool = Form(False)
):
    # Check if model is available
    if model is None or not TORCH_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Model is not available. PyTorch failed to load. Please check the installation."
        )
    
    # Parse georeference parameters
    try:
        geo_params = json.loads(georeference_params)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid georeference_params JSON")

    # Read image file
    contents = await file.read()
    image = Image.open(io.BytesIO(contents)).convert("RGB")
    original_size = image.size  # (width, height)
    
    # Auto-detect image source if requested
    detected_source = None
    detection_confidence = None
    if auto_detect_source and QML_AVAILABLE and qml_detector is not None:
        try:
            if qml_detector.is_available():
                detection_result = qml_detector.detect(image)
                detected_source = detection_result['source']
                detection_confidence = detection_result['confidence']
                # Override imageSource in geo_params if auto-detected
                geo_params['imageSource'] = detected_source
                print(f"Auto-detected image source: {detected_source} (confidence: {detection_confidence:.2f})")
        except Exception as e:
            print(f"Auto-detection failed: {e}, using manual selection")
    
    # Auto-detect image source if requested
    detected_source = None
    detection_confidence = None
    if auto_detect_source and QML_AVAILABLE and qml_detector is not None:
        try:
            if qml_detector.is_available():
                detection_result = qml_detector.detect(image)
                detected_source = detection_result['source']
                detection_confidence = detection_result['confidence']
                # Override imageSource in geo_params if auto-detected
                geo_params['imageSource'] = detected_source
                print(f"Auto-detected image source: {detected_source} (confidence: {detection_confidence:.2f})")
        except Exception as e:
            print(f"Auto-detection failed: {e}, using manual selection")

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

    # Georeference contours
    try:
        georeferenced_contours = georeference_contours(filtered_contours, geo_params, original_size)
    except Exception as e:
        print(f"Error in georeferencing: {e}")
        import traceback
        traceback.print_exc()
        # Fallback to pixel coordinates
        georeferenced_contours = [c.squeeze().tolist() if hasattr(c, 'squeeze') else c for c in filtered_contours]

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
    try:
        for i, contour in enumerate(georeferenced_contours):
            # Handle different contour formats
            # If contour is a numpy array, convert to list
            if hasattr(contour, 'tolist'):
                contour = contour.tolist()
            
            # Ensure contour is a list of coordinate pairs
            if not isinstance(contour, list) or len(contour) == 0:
                continue
                
            # Check if first element is a coordinate pair
            if not isinstance(contour[0], (list, tuple)) or len(contour[0]) < 2:
                continue
            
            # GeoJSON coordinates are [longitude, latitude], which corresponds to [x, y]
            if len(contour) > 2: # A polygon needs at least 3 points
                # Ensure the polygon is closed (first and last point are the same)
                if len(contour[0]) >= 2:
                    first_point = contour[0][:2] if isinstance(contour[0], list) else [contour[0][0], contour[0][1]]
                    last_point = contour[-1][:2] if isinstance(contour[-1], list) else [contour[-1][0], contour[-1][1]]
                    if first_point != last_point:
                        contour.append(first_point)
                
                # Ensure all coordinates are [lon, lat] format
                cleaned_contour = []
                for point in contour:
                    if isinstance(point, (list, tuple)) and len(point) >= 2:
                        cleaned_contour.append([float(point[0]), float(point[1])])
                
                if len(cleaned_contour) > 2:
                    geojson_features.append({
                        "type": "Feature",
                        "geometry": {
                            "type": "Polygon",
                            "coordinates": [cleaned_contour] # GeoJSON expects an array of rings
                        },
                        "properties": {
                            "id": i,
                            "area": cv2.contourArea(filtered_contours[i]) if i < len(filtered_contours) else 0
                        }
                    })
    except Exception as e:
        print(f"Error generating GeoJSON: {e}")
        import traceback
        traceback.print_exc()
    
    geojson_data = {
        "type": "FeatureCollection",
        "features": geojson_features
    }

    try:
        response_data = {
            "mask_image": mask_base64,
            "overlay_image": overlay_base64,
            "polygon_count": len(filtered_contours),
            "geojson": geojson_data
        }
        
        # Add auto-detection info if available
        if detected_source:
            response_data["detected_source"] = detected_source
            response_data["detection_confidence"] = detection_confidence
        
        return JSONResponse(content=response_data)
    except Exception as e:
        print(f"Error creating response: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error creating response: {str(e)}")
