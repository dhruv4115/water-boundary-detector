"""
Heuristic-based image source detector (no training data required).

Uses image characteristics to automatically detect source type:
- Satellite: High resolution, top-down view, specific patterns
- Drone: Medium resolution, angled view, horizon often visible
- Wall-mounted: Lower resolution, fixed perspective, specific angles
"""

import numpy as np
from PIL import Image
import cv2


class HeuristicImageSourceDetector:
    """
    Heuristic-based detector that works without training data.
    Uses image characteristics to classify source type.
    """
    
    def __init__(self):
        """Initialize heuristic detector."""
        self.class_names = ['satellite', 'drone', 'wall_mounted']
    
    def detect(self, image):
        """
        Detect image source type using heuristics.
        
        Args:
            image: PIL Image or numpy array (RGB)
            
        Returns:
            dict with 'source', 'confidence', and 'probabilities'
        """
        # Convert to numpy array if PIL Image
        if isinstance(image, Image.Image):
            image_array = np.array(image.convert('RGB'))
        else:
            image_array = image
        
        # Extract features
        features = self._extract_heuristic_features(image_array)
        
        # Score each class
        scores = {
            'satellite': self._score_satellite(features),
            'drone': self._score_drone(features),
            'wall_mounted': self._score_wall_mounted(features),
        }
        
        # Debug output
        print(f"Detection scores - Satellite: {scores['satellite']:.2f}, Drone: {scores['drone']:.2f}, Wall-mounted: {scores['wall_mounted']:.2f}")
        print(f"Key features - Pixels: {features['total_pixels']}, Sky: {features['sky_blue_presence']:.3f}, Perspective: {features['perspective_distortion']:.3f}, Sharpness: {features['sharpness']:.1f}")
        
        # Normalize scores to probabilities
        total_score = sum(scores.values())
        if total_score > 0:
            probabilities = {k: v / total_score for k, v in scores.items()}
        else:
            probabilities = {k: 1/3 for k in scores.keys()}
        
        # Get prediction
        predicted_class = max(scores, key=scores.get)
        confidence = probabilities[predicted_class]
        
        print(f"Predicted: {predicted_class} (confidence: {confidence:.2f})")
        
        return {
            'source': predicted_class,
            'confidence': confidence,
            'probabilities': probabilities,
            'features': features  # For debugging
        }
    
    def _extract_heuristic_features(self, image):
        """Extract heuristic features from image."""
        h, w = image.shape[:2]
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY) if len(image.shape) == 3 else image
        
        features = {}
        
        # 1. Resolution and size
        features['total_pixels'] = w * h
        features['width'] = w
        features['height'] = h
        features['aspect_ratio'] = w / h if h > 0 else 1.0
        features['is_landscape'] = w > h
        features['is_square'] = abs(w - h) / max(w, h) < 0.1
        
        # 2. Image statistics
        features['mean_intensity'] = np.mean(gray)
        features['std_intensity'] = np.std(gray)
        features['contrast'] = np.std(gray)
        
        # 3. Edge detection (for perspective/angle detection)
        edges = cv2.Canny(gray, 50, 150)
        features['edge_density'] = np.sum(edges > 0) / edges.size
        
        # 4. Horizon detection (for drone images)
        # Look for horizontal lines in the middle portion
        middle_portion = gray[h//4:3*h//4, :]
        horizontal_edges = cv2.Sobel(middle_portion, cv2.CV_64F, 0, 1, ksize=3)
        horizontal_strength = np.mean(np.abs(horizontal_edges))
        features['horizontal_structure'] = horizontal_strength
        
        # 5. Color distribution
        if len(image.shape) == 3:
            # Check for sky (blue) in top portion (drone indicator)
            top_portion = image[:h//3, :, :]
            blue_channel = top_portion[:, :, 2]  # B in RGB
            features['sky_blue_presence'] = np.mean(blue_channel > 150) / 255.0
            
            # Check for water (blue/green) in image
            blue_green_ratio = np.mean(image[:, :, 2] + image[:, :, 1]) / (np.mean(image[:, :, 0]) + 1)
            features['water_color_ratio'] = blue_green_ratio
            
            # Color variance (satellite images often have more color variation)
            color_variance = np.var(image, axis=(0, 1))
            features['color_variance'] = np.mean(color_variance)
        else:
            features['sky_blue_presence'] = 0
            features['water_color_ratio'] = 0
            features['color_variance'] = 0
        
        # 6. Perspective indicators
        # Check for vanishing points or perspective distortion
        # Use corner detection to estimate perspective
        corners = cv2.goodFeaturesToTrack(gray, maxCorners=100, qualityLevel=0.01, minDistance=10)
        if corners is not None and len(corners) > 10:
            # Calculate corner distribution
            corner_y = corners[:, 0, 1]
            corner_x = corners[:, 0, 0]
            y_variance = np.var(corner_y)
            x_variance = np.var(corner_x)
            features['perspective_distortion'] = abs(y_variance - x_variance) / (y_variance + x_variance + 1e-8)
        else:
            features['perspective_distortion'] = 0
        
        # 7. Texture uniformity (satellite images are often more uniform)
        # Use local standard deviation
        kernel_size = min(32, w//10, h//10)
        if kernel_size > 3:
            local_std = cv2.GaussianBlur(gray.astype(np.float32), (kernel_size, kernel_size), 0)
            local_std = np.abs(gray.astype(np.float32) - local_std)
            features['texture_uniformity'] = 1.0 / (1.0 + np.mean(local_std))
        else:
            features['texture_uniformity'] = 0.5
        
        # 8. Image quality indicators
        # High resolution + low noise = likely satellite
        # Use Laplacian variance as sharpness measure
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        features['sharpness'] = laplacian_var
        
        return features
    
    def _score_satellite(self, features):
        """Score how likely the image is from a satellite."""
        score = 0.0
        
        # High resolution indicator (satellite images are typically very high res)
        if features['total_pixels'] > 5000000:  # > 5MP (very high res)
            score += 3.0
        elif features['total_pixels'] > 2000000:  # > 2MP (high res)
            score += 2.0
        elif features['total_pixels'] > 1000000:  # > 1MP
            score += 1.0
        else:
            # Penalize low resolution for satellite
            score -= 1.0
        
        # Top-down view (low perspective distortion) - strong indicator
        if features['perspective_distortion'] < 0.2:
            score += 2.0
        elif features['perspective_distortion'] < 0.3:
            score += 1.0
        else:
            # Penalize high perspective (satellite is top-down)
            score -= 1.5
        
        # High color variance (satellite images often have diverse colors)
        if features['color_variance'] > 1000:
            score += 1.5
        elif features['color_variance'] > 500:
            score += 0.5
        
        # High sharpness (satellite images are typically very sharp)
        if features['sharpness'] > 500:
            score += 2.0
        elif features['sharpness'] > 200:
            score += 1.0
        elif features['sharpness'] < 50:
            # Penalize low sharpness
            score -= 1.0
        
        # Texture uniformity (satellite images are often more uniform)
        if features['texture_uniformity'] > 0.8:
            score += 1.0
        elif features['texture_uniformity'] > 0.7:
            score += 0.5
        
        # Square or landscape aspect ratio (common for satellite)
        if features['is_square']:
            score += 0.5
        elif 1.2 < features['aspect_ratio'] < 2.0:
            score += 0.5
        
        # Low sky presence (satellite is top-down, no sky) - strong indicator
        if features['sky_blue_presence'] < 0.1:
            score += 2.0
        elif features['sky_blue_presence'] < 0.2:
            score += 1.0
        else:
            # Penalize high sky presence (satellite doesn't show sky)
            score -= 1.5
        
        # Low edge density (satellite images are often more uniform)
        if features['edge_density'] < 0.15:
            score += 0.5
        
        return max(0, score)
    
    def _score_drone(self, features):
        """Score how likely the image is from a drone."""
        score = 0.0
        
        # Medium resolution (drones typically 0.5MP - 5MP)
        if 500000 < features['total_pixels'] < 5000000:  # 0.5MP - 5MP
            score += 3.0
        elif 200000 < features['total_pixels'] < 2000000:  # 0.2MP - 2MP
            score += 2.0
        elif features['total_pixels'] > 50000:  # At least 50k pixels
            score += 1.0
        elif features['total_pixels'] > 10000000:  # Very high res, less likely drone
            score -= 1.0
        
        # Angled view (some perspective distortion) - strong indicator
        if 0.3 < features['perspective_distortion'] < 0.7:
            score += 2.5
        elif 0.2 < features['perspective_distortion'] < 0.6:
            score += 1.5
        elif features['perspective_distortion'] < 0.1:
            # Very low distortion suggests top-down (satellite), not drone
            score -= 1.0
        
        # Sky presence (drones often capture sky) - very strong indicator
        if features['sky_blue_presence'] > 0.4:
            score += 3.0
        elif features['sky_blue_presence'] > 0.3:
            score += 2.0
        elif features['sky_blue_presence'] > 0.15:
            score += 1.0
        elif features['sky_blue_presence'] < 0.05:
            # Very low sky suggests top-down view
            score -= 1.5
        
        # Horizontal structure (horizon) - strong indicator
        if features['horizontal_structure'] > 100:
            score += 2.0
        elif features['horizontal_structure'] > 50:
            score += 1.5
        
        # Medium edge density (drones capture more varied scenes)
        if 0.15 < features['edge_density'] < 0.35:
            score += 1.0
        elif 0.1 < features['edge_density'] < 0.3:
            score += 0.5
        
        # Landscape orientation (common for drone photos)
        if features['is_landscape'] and features['aspect_ratio'] > 1.4:
            score += 1.0
        elif features['is_landscape'] and features['aspect_ratio'] > 1.2:
            score += 0.5
        
        # Medium color variance
        if 300 < features['color_variance'] < 1500:
            score += 1.0
        elif 200 < features['color_variance'] < 1000:
            score += 0.5
        
        # Medium sharpness (drones have good but not exceptional sharpness)
        if 100 < features['sharpness'] < 400:
            score += 1.0
        
        return max(0, score)
    
    def _score_wall_mounted(self, features):
        """Score how likely the image is from a wall-mounted camera."""
        score = 0.0
        
        # Lower resolution (security cameras, fixed cameras)
        if features['total_pixels'] < 500000:  # < 0.5MP
            score += 2.0
        elif features['total_pixels'] < 1000000:  # < 1MP
            score += 1.0
        
        # Fixed perspective (low distortion, fixed angle)
        if features['perspective_distortion'] < 0.2:
            score += 1.5
        
        # Lower sharpness (fixed cameras often have lower quality)
        if features['sharpness'] < 200:
            score += 1.0
        
        # Portrait or square orientation (common for fixed cameras)
        if not features['is_landscape'] or features['is_square']:
            score += 1.0
        
        # Lower color variance (fixed cameras, consistent lighting)
        if features['color_variance'] < 500:
            score += 1.0
        
        # High edge density in specific patterns (water boundaries)
        if features['edge_density'] > 0.15:
            score += 0.5
        
        # Low sky presence (wall-mounted cameras point down/forward, not up)
        if features['sky_blue_presence'] < 0.1:
            score += 1.0
        
        # Water color presence (wall-mounted cameras often monitor water)
        if features['water_color_ratio'] > 1.2:
            score += 1.0
        
        return max(0, score)
    
    def is_available(self):
        """Always available (no model needed)."""
        return True


# Global instance
_heuristic_detector = None

def get_heuristic_detector():
    """Get or create global heuristic detector instance."""
    global _heuristic_detector
    if _heuristic_detector is None:
        _heuristic_detector = HeuristicImageSourceDetector()
    return _heuristic_detector

def detect_image_source_heuristic(image):
    """
    Convenience function for heuristic detection.
    
    Args:
        image: PIL Image or numpy array
        
    Returns:
        dict with detection results
    """
    detector = get_heuristic_detector()
    return detector.detect(image)

