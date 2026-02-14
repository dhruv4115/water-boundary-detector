"""
Training script for VQC-based image source classifier.
"""

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
from pathlib import Path
from PIL import Image
import json
import pickle

from feature_extractor import ImageFeatureExtractor
from vqc_model import HybridQuantumClassical


class ImageSourceDataset(Dataset):
    """Dataset for image source classification."""
    
    def __init__(self, image_paths, labels, feature_extractor):
        """
        Initialize dataset.
        
        Args:
            image_paths: List of image file paths
            labels: List of labels (0: satellite, 1: drone, 2: wall_mounted)
            feature_extractor: Feature extractor instance
        """
        self.image_paths = image_paths
        self.labels = labels
        self.feature_extractor = feature_extractor
    
    def __len__(self):
        return len(self.image_paths)
    
    def __getitem__(self, idx):
        # Load image
        img_path = self.image_paths[idx]
        image = Image.open(img_path).convert('RGB')
        image_array = np.array(image)
        
        # Extract features
        features = self.feature_extractor.extract_features(image_array)
        
        # Convert to tensor
        features_tensor = torch.tensor(features, dtype=torch.float32)
        label_tensor = torch.tensor(self.labels[idx], dtype=torch.long)
        
        return features_tensor, label_tensor


def load_dataset(data_dir):
    """
    Load dataset from directory structure:
    data_dir/
        satellite/
            img1.jpg
            ...
        drone/
            img1.jpg
            ...
        wall_mounted/
            img1.jpg
            ...
    """
    data_dir = Path(data_dir)
    image_paths = []
    labels = []
    class_names = ['satellite', 'drone', 'wall_mounted']
    
    for class_idx, class_name in enumerate(class_names):
        class_dir = data_dir / class_name
        if not class_dir.exists():
            print(f"Warning: {class_dir} does not exist, skipping...")
            continue
        
        for img_file in class_dir.glob('*.jpg'):
            image_paths.append(str(img_file))
            labels.append(class_idx)
        
        for img_file in class_dir.glob('*.png'):
            image_paths.append(str(img_file))
            labels.append(class_idx)
        
        print(f"Loaded {len([p for p in image_paths if class_name in p])} images from {class_name}")
    
    return image_paths, labels, class_names


def train_vqc(
    data_dir,
    n_qubits=4,
    n_layers=2,
    batch_size=8,
    epochs=50,
    learning_rate=0.01,
    output_dir='models'
):
    """
    Train VQC classifier.
    
    Args:
        data_dir: Directory containing training data
        n_qubits: Number of qubits
        n_layers: Number of variational layers
        batch_size: Batch size for training
        epochs: Number of training epochs
        learning_rate: Learning rate
        output_dir: Directory to save trained model
    """
    print("=" * 60)
    print("Training VQC Image Source Classifier")
    print("=" * 60)
    
    # Load dataset
    print("\nLoading dataset...")
    image_paths, labels, class_names = load_dataset(data_dir)
    
    if len(image_paths) == 0:
        raise ValueError("No images found in dataset directory!")
    
    print(f"Total images: {len(image_paths)}")
    print(f"Classes: {class_names}")
    
    # Initialize feature extractor
    feature_extractor = ImageFeatureExtractor(target_dim=n_qubits)
    
    # Fit feature extractor on all images
    print("\nFitting feature extractor...")
    images = [np.array(Image.open(path).convert('RGB')) for path in image_paths]
    feature_extractor.fit(images)
    
    # Create dataset and dataloader
    dataset = ImageSourceDataset(image_paths, labels, feature_extractor)
    dataloader = DataLoader(dataset, batch_size=batch_size, shuffle=True)
    
    # Initialize model
    print(f"\nInitializing VQC model (n_qubits={n_qubits}, n_layers={n_layers})...")
    model = HybridQuantumClassical(n_qubits=n_qubits, n_layers=n_layers)
    
    # Loss and optimizer
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=learning_rate)
    
    # Training loop
    print("\nStarting training...")
    for epoch in range(epochs):
        model.train()
        total_loss = 0
        correct = 0
        total = 0
        
        for batch_idx, (features, labels_batch) in enumerate(dataloader):
            optimizer.zero_grad()
            
            # Forward pass
            outputs = model(features)
            loss = criterion(outputs, labels_batch)
            
            # Backward pass
            loss.backward()
            optimizer.step()
            
            # Statistics
            total_loss += loss.item()
            _, predicted = torch.max(outputs.data, 1)
            total += labels_batch.size(0)
            correct += (predicted == labels_batch).sum().item()
        
        accuracy = 100 * correct / total
        avg_loss = total_loss / len(dataloader)
        
        if (epoch + 1) % 10 == 0 or epoch == 0:
            print(f"Epoch [{epoch+1}/{epochs}] - Loss: {avg_loss:.4f}, Accuracy: {accuracy:.2f}%")
    
    print("\nTraining completed!")
    
    # Save model
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Save feature extractor
    with open(output_dir / 'feature_extractor.pkl', 'wb') as f:
        pickle.dump(feature_extractor, f)
    
    # Save model weights
    torch.save(model.state_dict(), output_dir / 'vqc_classifier.pth')
    
    # Save metadata
    metadata = {
        'n_qubits': n_qubits,
        'n_layers': n_layers,
        'class_names': class_names,
        'n_samples': len(image_paths),
    }
    with open(output_dir / 'vqc_metadata.json', 'w') as f:
        json.dump(metadata, f, indent=2)
    
    print(f"\nModel saved to {output_dir}")
    print(f"Final accuracy: {accuracy:.2f}%")
    
    return model, feature_extractor


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Train VQC Image Source Classifier')
    parser.add_argument('--data_dir', type=str, required=True, help='Directory containing training data')
    parser.add_argument('--n_qubits', type=int, default=4, help='Number of qubits')
    parser.add_argument('--n_layers', type=int, default=2, help='Number of variational layers')
    parser.add_argument('--batch_size', type=int, default=8, help='Batch size')
    parser.add_argument('--epochs', type=int, default=50, help='Number of epochs')
    parser.add_argument('--lr', type=float, default=0.01, help='Learning rate')
    parser.add_argument('--output_dir', type=str, default='models', help='Output directory')
    
    args = parser.parse_args()
    
    train_vqc(
        data_dir=args.data_dir,
        n_qubits=args.n_qubits,
        n_layers=args.n_layers,
        batch_size=args.batch_size,
        epochs=args.epochs,
        learning_rate=args.lr,
        output_dir=args.output_dir
    )

