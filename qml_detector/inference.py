"""
Inference function for VQC-based image source detection.
Falls back to heuristic detection if QML model is not available.
"""

import numpy as np
import torch
from PIL import Image
import pickle
import json
from pathlib import Path

try:
    from feature_extractor import ImageFeatureExtractor
    from vqc_model import HybridQuantumClassical
    VQC_AVAILABLE = True
except ImportError:
    VQC_AVAILABLE = False

from heuristic_detector import get_heuristic_detector


class ImageSourceDetector:
    """Detector for automatically identifying image source type."""
    
    def __init__(self, model_dir='models'):
        """
        Initialize detector.
        
        Args:
            model_dir: Directory containing trained model files
        """
        self.model_dir = Path(model_dir)
        self.feature_extractor = None
        self.model = None
        self.class_names = ['satellite', 'drone', 'wall_mounted']
        self._loaded = False
    
    def load_model(self):
        """Load trained model and feature extractor."""
        if self._loaded:
            return
        
        # Load metadata
        metadata_path = self.model_dir / 'vqc_metadata.json'
        if not metadata_path.exists():
            raise FileNotFoundError(f"Model metadata not found at {metadata_path}")
        
        with open(metadata_path, 'r') as f:
            metadata = json.load(f)
        
        n_qubits = metadata['n_qubits']
        n_layers = metadata['n_layers']
        self.class_names = metadata.get('class_names', self.class_names)
        
        # Load feature extractor
        feature_extractor_path = self.model_dir / 'feature_extractor.pkl'
        if not feature_extractor_path.exists():
            raise FileNotFoundError(f"Feature extractor not found at {feature_extractor_path}")
        
        with open(feature_extractor_path, 'rb') as f:
            self.feature_extractor = pickle.load(f)
        
        # Load model
        model_path = self.model_dir / 'vqc_classifier.pth'
        if not model_path.exists():
            raise FileNotFoundError(f"Model weights not found at {model_path}")
        
        self.model = HybridQuantumClassical(n_qubits=n_qubits, n_layers=n_layers)
        self.model.load_state_dict(torch.load(model_path, map_location='cpu'))
        self.model.eval()
        
        self._loaded = True
        print(f"Model loaded successfully from {self.model_dir}")
    
    def detect(self, image):
        """
        Detect image source type.
        
        Args:
            image: PIL Image or numpy array (RGB)
            
        Returns:
            dict with 'source' (str) and 'confidence' (float)
        """
        if not self._loaded:
            self.load_model()
        
        # Convert to numpy array if PIL Image
        if isinstance(image, Image.Image):
            image_array = np.array(image.convert('RGB'))
        else:
            image_array = image
        
        # Extract features
        features = self.feature_extractor.extract_features(image_array)
        
        # Predict
        with torch.no_grad():
            predicted_class, probabilities = self.model.predict(features)
        
        source = self.class_names[predicted_class]
        confidence = float(probabilities[predicted_class])
        
        return {
            'source': source,
            'confidence': confidence,
            'probabilities': {
                self.class_names[i]: float(prob) 
                for i, prob in enumerate(probabilities)
            }
        }
    
    def is_available(self):
        """Check if QML model is available."""
        try:
            if not self._loaded:
                self.load_model()
            return True
        except Exception as e:
            print(f"QML model not available: {e}")
            return False


class HybridImageSourceDetector:
    """
    Hybrid detector that uses QML if available, falls back to heuristics.
    """
    
    def __init__(self, model_dir='models', use_heuristic_fallback=True):
        """
        Initialize hybrid detector.
        
        Args:
            model_dir: Directory containing trained QML model
            use_heuristic_fallback: Use heuristic detector if QML unavailable
        """
        self.model_dir = Path(model_dir)
        self.use_heuristic_fallback = use_heuristic_fallback
        self.qml_detector = None
        self.heuristic_detector = None
        
        # Try to initialize QML detector
        if VQC_AVAILABLE:
            try:
                self.qml_detector = ImageSourceDetector(model_dir=model_dir)
                if self.qml_detector.is_available():
                    print("QML detector initialized successfully")
                else:
                    print("QML detector model not trained, will use heuristics")
                    self.qml_detector = None
            except Exception as e:
                print(f"QML detector initialization failed: {e}, using heuristics")
                self.qml_detector = None
        
        # Initialize heuristic detector as fallback
        if use_heuristic_fallback:
            self.heuristic_detector = get_heuristic_detector()
            print("Heuristic detector initialized (always available)")
    
    def detect(self, image):
        """
        Detect image source type.
        Uses QML if available, otherwise uses heuristics.
        
        Args:
            image: PIL Image or numpy array
            
        Returns:
            dict with detection results
        """
        # Try QML first if available
        if self.qml_detector is not None and self.qml_detector.is_available():
            try:
                result = self.qml_detector.detect(image)
                result['method'] = 'qml'
                return result
            except Exception as e:
                print(f"QML detection failed: {e}, falling back to heuristics")
        
        # Fallback to heuristics
        if self.heuristic_detector is not None:
            result = self.heuristic_detector.detect(image)
            result['method'] = 'heuristic'
            return result
        
        # Last resort: return default
        return {
            'source': 'satellite',
            'confidence': 0.33,
            'probabilities': {'satellite': 0.33, 'drone': 0.33, 'wall_mounted': 0.33},
            'method': 'default'
        }
    
    def is_available(self):
        """Check if detector is available (always true with heuristic fallback)."""
        return True


# Global detector instance (uses hybrid approach)
_detector = None

def get_detector(model_dir='models', use_heuristic_fallback=True):
    """
    Get or create global detector instance.
    Uses hybrid approach: QML if available, heuristics as fallback.
    
    Args:
        model_dir: Directory containing trained QML model
        use_heuristic_fallback: Use heuristic detector if QML unavailable
    """
    global _detector
    if _detector is None:
        _detector = HybridImageSourceDetector(model_dir=model_dir, use_heuristic_fallback=use_heuristic_fallback)
    return _detector

def detect_image_source(image, model_dir='models'):
    """
    Convenience function to detect image source.
    Automatically uses QML if available, otherwise uses heuristics.
    
    Args:
        image: PIL Image or numpy array
        model_dir: Directory containing trained QML model
        
    Returns:
        dict with detection results
    """
    detector = get_detector(model_dir)
    return detector.detect(image)

