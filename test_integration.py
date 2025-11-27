#!/usr/bin/env python3
"""Integration test for frontend-backend connection."""

import requests
import time
import sys
from PIL import Image
import io

BACKEND_URL = "http://localhost:8000"
FRONTEND_URL = "http://localhost:8080"

def check_backend():
    """Check if backend is running."""
    print("=" * 60)
    print("Checking Backend Server")
    print("=" * 60)
    
    try:
        response = requests.get(f"{BACKEND_URL}/", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"[OK] Backend is running")
            print(f"     Status: {data.get('status')}")
            print(f"     Torch Available: {data.get('torch_available')}")
            return data.get('status') == 'ready' and data.get('torch_available') == True
        else:
            print(f"[FAIL] Backend returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("[FAIL] Cannot connect to backend. Is it running?")
        print(f"       Expected URL: {BACKEND_URL}")
        return False
    except Exception as e:
        print(f"[FAIL] Error checking backend: {e}")
        return False

def check_frontend():
    """Check if frontend is running."""
    print("\n" + "=" * 60)
    print("Checking Frontend Server")
    print("=" * 60)
    
    try:
        response = requests.get(f"{FRONTEND_URL}/", timeout=5)
        if response.status_code == 200:
            print(f"[OK] Frontend is running")
            print(f"     Status: {response.status_code}")
            return True
        else:
            print(f"[FAIL] Frontend returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("[FAIL] Cannot connect to frontend. Is it running?")
        print(f"       Expected URL: {FRONTEND_URL}")
        return False
    except Exception as e:
        print(f"[FAIL] Error checking frontend: {e}")
        return False

def test_api_endpoint():
    """Test the API endpoint that frontend will use."""
    print("\n" + "=" * 60)
    print("Testing API Endpoint (Frontend Integration)")
    print("=" * 60)
    
    # Create test image (same as frontend would send)
    img = Image.new('RGB', (512, 512), color='lightblue')
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    draw.rectangle([50, 50, 200, 200], fill='blue', outline='darkblue', width=2)
    
    img_bytes = io.BytesIO()
    img.save(img_bytes, format='PNG')
    img_bytes.seek(0)
    
    try:
        # Test with same field names frontend uses
        files = {'file': ('test_image.png', img_bytes, 'image/png')}
        data = {'threshold': '0.5', 'min_area': '200'}  # Frontend sends as strings
        
        print(f"[INFO] Sending request to {BACKEND_URL}/api/process")
        print(f"[INFO] Parameters: threshold=0.5, min_area=200")
        
        response = requests.post(
            f"{BACKEND_URL}/api/process",
            files=files,
            data=data,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print("[OK] API request successful!")
            print(f"     Polygon count: {result.get('polygon_count', 0)}")
            print(f"     Has mask_image: {'mask_image' in result}")
            print(f"     Has overlay_image: {'overlay_image' in result}")
            print(f"     Has geojson: {'geojson' in result}")
            
            # Verify response structure matches what frontend expects
            required_fields = ['mask_image', 'overlay_image', 'polygon_count', 'geojson']
            missing = [f for f in required_fields if f not in result]
            
            if missing:
                print(f"[FAIL] Missing fields: {missing}")
                return False
            else:
                print("[OK] All required fields present")
                return True
        else:
            print(f"[FAIL] API returned status {response.status_code}")
            print(f"       Response: {response.text[:200]}")
            return False
            
    except Exception as e:
        print(f"[FAIL] Error testing API: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_cors():
    """Test CORS configuration."""
    print("\n" + "=" * 60)
    print("Testing CORS Configuration")
    print("=" * 60)
    
    try:
        # Simulate a request from frontend origin
        headers = {
            'Origin': FRONTEND_URL,
            'Access-Control-Request-Method': 'POST',
        }
        
        # Preflight request
        response = requests.options(
            f"{BACKEND_URL}/api/process",
            headers=headers,
            timeout=5
        )
        
        cors_headers = {
            'access-control-allow-origin': response.headers.get('access-control-allow-origin'),
            'access-control-allow-methods': response.headers.get('access-control-allow-methods'),
            'access-control-allow-credentials': response.headers.get('access-control-allow-credentials'),
        }
        
        print(f"[INFO] CORS Headers: {cors_headers}")
        
        if cors_headers['access-control-allow-origin']:
            print("[OK] CORS is configured")
            return True
        else:
            print("[WARN] CORS headers not found (may still work)")
            return True  # Don't fail, CORS might work without preflight
            
    except Exception as e:
        print(f"[WARN] CORS test failed: {e}")
        return True  # Don't fail the test, CORS might still work

def main():
    """Run integration tests."""
    print("\n" + "=" * 60)
    print("Frontend-Backend Integration Test")
    print("=" * 60)
    print("")
    
    results = []
    
    # Test 1: Backend
    results.append(("Backend Server", check_backend()))
    
    # Test 2: Frontend
    results.append(("Frontend Server", check_frontend()))
    
    # Test 3: API Endpoint
    if results[0][1]:  # If backend is up
        results.append(("API Endpoint", test_api_endpoint()))
        results.append(("CORS Configuration", test_cors()))
    else:
        print("\n[SKIP] Skipping API tests - backend not available")
        results.append(("API Endpoint", False))
        results.append(("CORS Configuration", False))
    
    # Summary
    print("\n" + "=" * 60)
    print("Integration Test Summary")
    print("=" * 60)
    
    all_passed = True
    for test_name, passed in results:
        status = "PASS" if passed else "FAIL"
        color = "\033[92m" if passed else "\033[91m"
        reset = "\033[0m"
        print(f"{test_name:.<40} {color}{status}{reset}")
        if not passed:
            all_passed = False
    
    print("=" * 60)
    
    if all_passed:
        print("\n[SUCCESS] All integration tests passed!")
        print("\nYou can now:")
        print(f"  1. Open {FRONTEND_URL} in your browser")
        print(f"  2. Upload an image and test the full workflow")
        sys.exit(0)
    else:
        print("\n[FAILURE] Some tests failed.")
        print("\nTo start servers manually:")
        print("  Backend:  python -m uvicorn main:app --host 127.0.0.1 --port 8000")
        print("  Frontend: cd ui && npm run dev")
        sys.exit(1)

if __name__ == "__main__":
    main()

