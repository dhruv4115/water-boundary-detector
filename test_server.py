#!/usr/bin/env python3
"""Test script to verify the backend server is working correctly."""

import requests
import json
import sys

BASE_URL = "http://localhost:8000"

def test_root_endpoint():
    """Test the root endpoint."""
    print("=" * 50)
    print("Testing Root Endpoint (GET /)")
    print("=" * 50)
    try:
        response = requests.get(f"{BASE_URL}/")
        response.raise_for_status()
        data = response.json()
        print(f"[OK] Status Code: {response.status_code}")
        print(f"[OK] Response: {json.dumps(data, indent=2)}")
        
        if data.get("torch_available"):
            print("[OK] PyTorch is available")
        else:
            print("[FAIL] PyTorch is NOT available - model won't work")
            
        if data.get("status") == "ready":
            print("[OK] Model is loaded and ready")
        else:
            print("[FAIL] Model is NOT loaded")
            
        return data.get("torch_available") and data.get("status") == "ready"
    except requests.exceptions.ConnectionError:
        print("[FAIL] Error: Cannot connect to server. Is it running?")
        return False
    except Exception as e:
        print(f"[FAIL] Error: {e}")
        return False

def test_process_endpoint_with_dummy():
    """Test the process endpoint (will fail without model, but tests endpoint exists)."""
    print("\n" + "=" * 50)
    print("Testing Process Endpoint (POST /api/process)")
    print("=" * 50)
    
    # Create a simple test image (1x1 pixel PNG)
    from PIL import Image
    import io
    
    # Create a small test image
    img = Image.new('RGB', (100, 100), color='blue')
    img_bytes = io.BytesIO()
    img.save(img_bytes, format='PNG')
    img_bytes.seek(0)
    
    try:
        files = {'file': ('test.png', img_bytes, 'image/png')}
        data = {'threshold': 0.5, 'min_area': 100}
        
        response = requests.post(f"{BASE_URL}/api/process", files=files, data=data)
        
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("[OK] Request successful!")
            print(f"  - Polygon count: {result.get('polygon_count', 0)}")
            print(f"  - Mask image length: {len(result.get('mask_image', ''))} chars")
            print(f"  - Overlay image length: {len(result.get('overlay_image', ''))} chars")
            print(f"  - GeoJSON features: {len(result.get('geojson', {}).get('features', []))}")
            return True
        elif response.status_code == 503:
            print("[FAIL] Service Unavailable - Model not loaded")
            print(f"  Response: {response.text}")
            return False
        else:
            print(f"[FAIL] Error: {response.status_code}")
            print(f"  Response: {response.text[:200]}")
            return False
    except requests.exceptions.ConnectionError:
        print("[FAIL] Error: Cannot connect to server")
        return False
    except Exception as e:
        print(f"[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("\nBackend Server Test Suite")
    print("=" * 50)
    
    # Test 1: Root endpoint
    root_ok = test_root_endpoint()
    
    # Test 2: Process endpoint (only if model is available)
    if root_ok:
        process_ok = test_process_endpoint_with_dummy()
        
        print("\n" + "=" * 50)
        print("Test Summary")
        print("=" * 50)
        print(f"Root Endpoint: {'PASS' if root_ok else 'FAIL'}")
        print(f"Process Endpoint: {'PASS' if process_ok else 'FAIL'}")
        
        if root_ok and process_ok:
            print("\nAll tests passed! Backend is working correctly.")
            sys.exit(0)
        else:
            print("\nSome tests failed. Check the output above.")
            sys.exit(1)
    else:
        print("\nModel is not available. Cannot test process endpoint.")
        print("Please check that PyTorch is installed correctly.")
        sys.exit(1)

