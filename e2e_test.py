#!/usr/bin/env python3
"""End-to-end test for the Water Boundary Detector backend."""

import requests
import json
import time
import sys
import subprocess
import os
from PIL import Image
import io

BASE_URL = "http://localhost:8001"
SERVER_STARTUP_TIME = 15

def create_test_image():
    """Create a simple test image with some colored regions."""
    # Create a 512x512 image with blue (water-like) regions
    img = Image.new('RGB', (512, 512), color='lightblue')
    
    # Draw some blue rectangles to simulate water
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    
    # Draw some water-like regions
    draw.rectangle([50, 50, 200, 200], fill='blue', outline='darkblue', width=2)
    draw.rectangle([300, 300, 450, 450], fill='blue', outline='darkblue', width=2)
    draw.ellipse([250, 100, 400, 250], fill='blue', outline='darkblue', width=2)
    
    # Convert to bytes
    img_bytes = io.BytesIO()
    img.save(img_bytes, format='PNG')
    img_bytes.seek(0)
    return img_bytes

def start_server():
    """Start the uvicorn server in the background."""
    print("=" * 60)
    print("Starting Backend Server")
    print("=" * 60)
    
    # Check if server is already running
    try:
        response = requests.get(f"{BASE_URL}/", timeout=2)
        print("[INFO] Server is already running!")
        return True
    except:
        pass
    
    # Start server
    try:
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8001"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        )
        print(f"[INFO] Server process started (PID: {process.pid})")
        print(f"[INFO] Waiting {SERVER_STARTUP_TIME} seconds for server to start...")
        
        # Wait and check if server is ready
        for i in range(SERVER_STARTUP_TIME):
            time.sleep(1)
            try:
                response = requests.get(f"{BASE_URL}/", timeout=2)
                if response.status_code == 200:
                    print(f"[OK] Server is ready! (started in {i+1} seconds)")
                    return True
            except:
                pass
            if (i + 1) % 3 == 0:
                print(f"[INFO] Still waiting... ({i+1}/{SERVER_STARTUP_TIME}s)")
        
        # Final check
        try:
            response = requests.get(f"{BASE_URL}/", timeout=2)
            if response.status_code == 200:
                print("[OK] Server is ready!")
                return True
        except Exception as e:
            print(f"[ERROR] Server did not start: {e}")
            print(f"[INFO] Process status: {process.poll()}")
            if process.stdout:
                try:
                    output = process.stdout.read()
                    if output:
                        print(f"[INFO] Server output: {output[:500]}")
                except:
                    pass
            return False
    except Exception as e:
        print(f"[ERROR] Failed to start server: {e}")
        return False

def test_root_endpoint():
    """Test the root endpoint."""
    print("\n" + "=" * 60)
    print("Test 1: Root Endpoint (GET /)")
    print("=" * 60)
    
    try:
        response = requests.get(f"{BASE_URL}/", timeout=10)
        response.raise_for_status()
        data = response.json()
        
        print(f"[OK] Status Code: {response.status_code}")
        print(f"[OK] Response: {json.dumps(data, indent=2)}")
        
        # Verify expected fields
        assert "message" in data, "Missing 'message' field"
        assert "status" in data, "Missing 'status' field"
        assert "torch_available" in data, "Missing 'torch_available' field"
        
        torch_available = data.get("torch_available", False)
        status = data.get("status", "error")
        
        if torch_available:
            print("[OK] PyTorch is available")
        else:
            print("[FAIL] PyTorch is NOT available - model won't work")
            return False
            
        if status == "ready":
            print("[OK] Model is loaded and ready")
            return True
        else:
            print(f"[FAIL] Model status is '{status}' (expected 'ready')")
            return False
            
    except requests.exceptions.ConnectionError:
        print("[FAIL] Cannot connect to server. Is it running?")
        return False
    except Exception as e:
        print(f"[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_process_endpoint():
    """Test the process endpoint with a test image."""
    print("\n" + "=" * 60)
    print("Test 2: Process Endpoint (POST /api/process)")
    print("=" * 60)
    
    # Create test image
    print("[INFO] Creating test image...")
    img_bytes = create_test_image()
    
    try:
        files = {'file': ('test_image.png', img_bytes, 'image/png')}
        data = {'threshold': 0.5, 'min_area': 100}
        
        print("[INFO] Sending request to /api/process...")
        print(f"[INFO] Parameters: threshold={data['threshold']}, min_area={data['min_area']}")
        
        response = requests.post(
            f"{BASE_URL}/api/process",
            files=files,
            data=data,
            timeout=30
        )
        
        print(f"[INFO] Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("[OK] Request successful!")
            
            # Verify response structure
            assert "mask_image" in result, "Missing 'mask_image' field"
            assert "overlay_image" in result, "Missing 'overlay_image' field"
            assert "polygon_count" in result, "Missing 'polygon_count' field"
            assert "geojson" in result, "Missing 'geojson' field"
            
            print(f"[OK] Polygon count: {result.get('polygon_count', 0)}")
            print(f"[OK] Mask image (base64 length): {len(result.get('mask_image', ''))} chars")
            print(f"[OK] Overlay image (base64 length): {len(result.get('overlay_image', ''))} chars")
            
            # Verify GeoJSON structure
            geojson = result.get('geojson', {})
            assert geojson.get('type') == 'FeatureCollection', "Invalid GeoJSON type"
            features = geojson.get('features', [])
            print(f"[OK] GeoJSON features: {len(features)}")
            
            # Verify base64 images can be decoded
            import base64
            try:
                mask_data = base64.b64decode(result['mask_image'])
                overlay_data = base64.b64decode(result['overlay_image'])
                print(f"[OK] Mask image decoded: {len(mask_data)} bytes")
                print(f"[OK] Overlay image decoded: {len(overlay_data)} bytes")
                
                # Verify they're valid PNGs
                mask_img = Image.open(io.BytesIO(mask_data))
                overlay_img = Image.open(io.BytesIO(overlay_data))
                print(f"[OK] Mask image size: {mask_img.size}")
                print(f"[OK] Overlay image size: {overlay_img.size}")
                
            except Exception as e:
                print(f"[FAIL] Failed to decode images: {e}")
                return False
            
            # Print sample GeoJSON feature
            if features:
                sample_feature = features[0]
                print(f"[OK] Sample GeoJSON feature:")
                print(f"     Type: {sample_feature.get('type')}")
                print(f"     Geometry type: {sample_feature.get('geometry', {}).get('type')}")
                print(f"     Properties: {sample_feature.get('properties', {})}")
            
            return True
            
        elif response.status_code == 503:
            print("[FAIL] Service Unavailable - Model not loaded")
            print(f"      Response: {response.text}")
            return False
        else:
            print(f"[FAIL] Unexpected status code: {response.status_code}")
            print(f"      Response: {response.text[:500]}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("[FAIL] Cannot connect to server")
        return False
    except Exception as e:
        print(f"[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_error_handling():
    """Test error handling with invalid input."""
    print("\n" + "=" * 60)
    print("Test 3: Error Handling")
    print("=" * 60)
    
    # Test with invalid file
    try:
        files = {'file': ('invalid.txt', io.BytesIO(b'not an image'), 'text/plain')}
        data = {'threshold': 0.5, 'min_area': 100}
        
        response = requests.post(
            f"{BASE_URL}/api/process",
            files=files,
            data=data,
            timeout=10
        )
        
        # Should either return 400/422 (validation error) or 500 (processing error)
        if response.status_code in [400, 422, 500]:
            print(f"[OK] Server correctly rejected invalid input (status: {response.status_code})")
            return True
        else:
            print(f"[WARN] Unexpected status for invalid input: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"[FAIL] Error during error handling test: {e}")
        return False

def main():
    """Run all end-to-end tests."""
    print("\n" + "=" * 60)
    print("Water Boundary Detector - End-to-End Test Suite")
    print("=" * 60)
    
    # Start server
    if not start_server():
        print("\n[FAIL] Could not start server. Exiting.")
        sys.exit(1)
    
    # Run tests
    results = []
    
    # Test 1: Root endpoint
    results.append(("Root Endpoint", test_root_endpoint()))
    
    # Test 2: Process endpoint (only if model is available)
    if results[0][1]:  # If root endpoint passed
        results.append(("Process Endpoint", test_process_endpoint()))
        results.append(("Error Handling", test_error_handling()))
    else:
        print("\n[SKIP] Skipping process endpoint test - model not available")
        results.append(("Process Endpoint", False))
        results.append(("Error Handling", False))
    
    # Print summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    
    all_passed = True
    for test_name, passed in results:
        status = "PASS" if passed else "FAIL"
        print(f"{test_name:.<40} {status}")
        if not passed:
            all_passed = False
    
    print("=" * 60)
    
    if all_passed:
        print("\n[SUCCESS] All end-to-end tests passed!")
        sys.exit(0)
    else:
        print("\n[FAILURE] Some tests failed. Check the output above.")
        sys.exit(1)

if __name__ == "__main__":
    main()

