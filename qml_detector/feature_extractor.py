"""
Feature extraction for QML-based image source detection.

Extracts classical features from images that will be fed into the VQC.
"""

import numpy as np
from PIL import Image
import cv2
from sklearn.decomposition import PCA
from skimage.feature import graycomatrix, graycoprops
from skimage import color


class ImageFeatureExtractor:
    """Extract features from images for quantum circuit input."""
    
    def __init__(self, target_dim=4):
        """
        Initialize feature extractor.
        
        Args:
            target_dim: Target dimensionality for quantum circuit (number of qubits)
        """
        self.target_dim = target_dim
        self.pca = None
        self.feature_mean = None
        self.feature_std = None
        self._fitted = False
    
    def extract_features(self, image: np.ndarray) -> np.ndarray:
        """
        Extract features from an image.
        
        Args:
            image: RGB image as numpy array (H, W, 3)
            
        Returns:
            Feature vector
        """
        features = []
        
        # 1. Basic image statistics
        features.extend(self._extract_basic_stats(image))
        
        # 2. Color histogram features
        features.extend(self._extract_color_features(image))
        
        # 3. Edge and texture features
        features.extend(self._extract_texture_features(image))
        
        # 4. Geometric features
        features.extend(self._extract_geometric_features(image))
        
        # 5. Frequency domain features
        features.extend(self._extract_frequency_features(image))
        
        feature_vector = np.array(features)
        
        # Normalize if already fitted
        if self._fitted:
            feature_vector = (feature_vector - self.feature_mean) / (self.feature_std + 1e-8)
            # Apply PCA if fitted
            if self.pca is not None:
                feature_vector = self.pca.transform(feature_vector.reshape(1, -1))[0]
        
        return feature_vector
    
    def _extract_basic_stats(self, image: np.ndarray) -> list:
        """Extract basic statistical features."""
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY) if len(image.shape) == 3 else image
        
        features = [
            np.mean(gray),
            np.std(gray),
            np.median(gray),
            np.percentile(gray, 25),
            np.percentile(gray, 75),
        ]
        return features
    
    def _extract_color_features(self, image: np.ndarray) -> list:
        """Extract color-based features."""
        features = []
        
        # RGB channel statistics
        for channel in range(3):
            channel_data = image[:, :, channel]
            features.extend([
                np.mean(channel_data),
                np.std(channel_data),
            ])
        
        # Color histogram (reduced bins)
        hist_r = np.histogram(image[:, :, 0], bins=8, range=(0, 256))[0]
        hist_g = np.histogram(image[:, :, 1], bins=8, range=(0, 256))[0]
        hist_b = np.histogram(image[:, :, 2], bins=8, range=(0, 256))[0]
        
        # Use first few moments of histograms
        features.extend([
            np.mean(hist_r),
            np.std(hist_r),
            np.mean(hist_g),
            np.std(hist_g),
            np.mean(hist_b),
            np.std(hist_b),
        ])
        
        return features
    
    def _extract_texture_features(self, image: np.ndarray) -> list:
        """Extract texture features using GLCM."""
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY) if len(image.shape) == 3 else image
        
        # Quantize to 8 levels for GLCM
        gray_quantized = (gray / 32).astype(np.uint8)
        
        features = []
        
        try:
            # Calculate GLCM
            glcm = graycomatrix(
                gray_quantized,
                distances=[1, 2],
                angles=[0, np.pi/4, np.pi/2, 3*np.pi/4],
                levels=8,
                symmetric=True,
                normed=True
            )
            
            # Extract properties
            for prop in ['contrast', 'dissimilarity', 'homogeneity', 'energy', 'correlation']:
                props = graycoprops(glcm, prop)
                features.extend([
                    np.mean(props),
                    np.std(props),
                ])
        except Exception:
            # If GLCM fails, use edge density instead
            edges = cv2.Canny(gray, 50, 150)
            edge_density = np.sum(edges > 0) / edges.size
            features.extend([edge_density, 0, 0, 0, 0, 0, 0, 0, 0, 0])
        
        # Edge density
        edges = cv2.Canny(gray, 50, 150)
        edge_density = np.sum(edges > 0) / edges.size
        features.append(edge_density)
        
        return features
    
    def _extract_geometric_features(self, image: np.ndarray) -> list:
        """Extract geometric features."""
        h, w = image.shape[:2]
        
        features = [
            w / h,  # Aspect ratio
            w * h,  # Total pixels (normalized)
            w,
            h,
        ]
        
        return features
    
    def _extract_frequency_features(self, image: np.ndarray) -> list:
        """Extract frequency domain features."""
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY) if len(image.shape) == 3 else image
        
        # FFT
        fft = np.fft.fft2(gray)
        fft_magnitude = np.abs(fft)
        
        # Low and high frequency energy
        h, w = gray.shape
        center_h, center_w = h // 2, w // 2
        radius = min(h, w) // 4
        
        # Create mask for low frequencies
        y, x = np.ogrid[:h, :w]
        mask = (x - center_w)**2 + (y - center_h)**2 <= radius**2
        
        low_freq_energy = np.sum(fft_magnitude[mask])
        high_freq_energy = np.sum(fft_magnitude[~mask])
        total_energy = np.sum(fft_magnitude)
        
        features = [
            low_freq_energy / (total_energy + 1e-8),
            high_freq_energy / (total_energy + 1e-8),
        ]
        
        return features
    
    def fit(self, images: list):
        """
        Fit the feature extractor on a dataset.
        This computes normalization parameters and PCA.
        
        Args:
            images: List of images (numpy arrays)
        """
        print("Extracting features from training images...")
        all_features = []
        
        for img in images:
            features = self.extract_features(img)
            all_features.append(features)
        
        all_features = np.array(all_features)
        
        # Compute normalization parameters
        self.feature_mean = np.mean(all_features, axis=0)
        self.feature_std = np.std(all_features, axis=0) + 1e-8
        
        # Normalize
        normalized_features = (all_features - self.feature_mean) / self.feature_std
        
        # Fit PCA for dimensionality reduction
        if normalized_features.shape[1] > self.target_dim:
            self.pca = PCA(n_components=self.target_dim)
            self.pca.fit(normalized_features)
            print(f"PCA fitted: {normalized_features.shape[1]} -> {self.target_dim} dimensions")
        else:
            print(f"Features already at target dimension: {normalized_features.shape[1]}")
        
        self._fitted = True
    
    def get_feature_dim(self) -> int:
        """Get the output feature dimension."""
        if self.pca is not None:
            return self.target_dim
        # Return approximate dimension (will be computed on first extraction)
        return self.target_dim

