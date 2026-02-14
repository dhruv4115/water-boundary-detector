import requests
import base64
import json
from PIL import Image
import io
import argparse
import os

def test_satellite_image(image_path):
    """
    Tests the satellite image processing API.

    Args:
        image_path (str): The path to the satellite image.
    """
    url = "http://localhost:8000/api/process"
    
    # --- Load Georeferencing Data ---
    metadata_path = os.path.splitext(image_path)[0] + ".json"
    if not os.path.exists(metadata_path):
        print(f"Metadata file not found at: {metadata_path}")
        return
        
    with open(metadata_path, "r") as f:
        georeference_params = json.load(f)
        
    # Convert .tif to .png
    with Image.open(image_path) as img:
        img_byte_arr = io.BytesIO()
        img.save(img_byte_arr, format='PNG')
        img_byte_arr = img_byte_arr.getvalue()

    files = {
        "file": (os.path.basename(image_path), img_byte_arr, "image/png"),
        "georeference_params": (None, json.dumps(georeference_params), "application/json")
    }
    
    try:
        response = requests.post(url, files=files)
        response.raise_for_status()  # Raise an exception for bad status codes
        
        data = response.json()
        
        # --- Save Mask Image ---
        mask_b64 = data["mask_image"]
        mask_bytes = base64.b64decode(mask_b64)
        mask_filename = os.path.splitext(os.path.basename(image_path))[0] + "_mask.png"
        with open(mask_filename, "wb") as f:
            f.write(mask_bytes)
        print(f"Mask image saved to {mask_filename}")
        
        # --- Save Overlay Image ---
        overlay_b64 = data["overlay_image"]
        overlay_bytes = base64.b64decode(overlay_b64)
        overlay_filename = os.path.splitext(os.path.basename(image_path))[0] + "_overlay.png"
        with open(overlay_filename, "wb") as f:
            f.write(overlay_bytes)
        print(f"Overlay image saved to {overlay_filename}")
        
        # --- Print GeoJSON ---
        print("\nGeoJSON Output:")
        print(json.dumps(data["geojson"], indent=2))
        
    except requests.exceptions.RequestException as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test satellite image.")
    parser.add_argument(
        "image_path",
        type=str,
        help="The path to the satellite image to test.",
    )
    args = parser.parse_args()
    
    # Start the server
    os.system("start powershell -ExecutionPolicy Bypass -NoExit -Command \".\\run_server.ps1\"")
    
    test_satellite_image(args.image_path)
