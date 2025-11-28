"""
Variational Quantum Circuit (VQC) for image source classification.

Uses PennyLane to implement a quantum neural network for 3-class classification.
"""

import pennylane as qml
import numpy as np
import torch
import torch.nn as nn


class VQCClassifier:
    """
    Variational Quantum Circuit for image source classification.
    
    Classifies images into: satellite, drone, wall_mounted
    """
    
    def __init__(self, n_qubits=4, n_layers=2, device='default.qubit'):
        """
        Initialize VQC classifier.
        
        Args:
            n_qubits: Number of qubits (should match feature dimension)
            n_layers: Number of variational layers
            device: PennyLane device ('default.qubit', 'lightning.qubit', etc.)
        """
        self.n_qubits = n_qubits
        self.n_layers = n_layers
        self.device = qml.device(device, wires=n_qubits)
        
        # Create quantum circuit
        self.qnode = qml.QNode(self._quantum_circuit, self.device, interface='torch')
        
        # Initialize weights
        self.weights = self._init_weights()
        
    def _init_weights(self):
        """Initialize variational parameters."""
        # Each layer has rotation parameters for each qubit
        # Plus entangling gates
        weights_per_layer = self.n_qubits * 3  # RY, RZ rotations per qubit
        
        # Total weights: layers * weights_per_layer
        total_weights = self.n_layers * weights_per_layer
        
        # Initialize with small random values
        weights = torch.nn.Parameter(
            torch.randn(total_weights, requires_grad=True) * 0.1
        )
        return weights
    
    def _quantum_circuit(self, features, weights):
        """
        Define the variational quantum circuit.
        
        Args:
            features: Input features (will be encoded into quantum state)
            weights: Variational parameters
            
        Returns:
            Expectation values for classification
        """
        # Encode classical features into quantum state
        for i in range(self.n_qubits):
            # Use angle encoding: features -> rotation angles
            qml.RY(features[i], wires=i)
        
        # Variational layers
        weights_per_layer = self.n_qubits * 3
        for layer in range(self.n_layers):
            # Rotation gates
            for i in range(self.n_qubits):
                idx = layer * weights_per_layer + i * 3
                qml.RY(weights[idx], wires=i)
                qml.RZ(weights[idx + 1], wires=i)
                qml.RY(weights[idx + 2], wires=i)
            
            # Entangling gates (ring topology)
            for i in range(self.n_qubits):
                qml.CNOT(wires=[i, (i + 1) % self.n_qubits])
        
        # Measure expectation values on Z-basis
        # Return measurements for all qubits
        return [qml.expval(qml.PauliZ(wires=i)) for i in range(self.n_qubits)]
    
    def forward(self, features):
        """
        Forward pass through the quantum circuit.
        
        Args:
            features: Input feature vector (n_qubits dimensions)
            
        Returns:
            Quantum circuit output (expectation values)
        """
        # Ensure features are in correct format
        if isinstance(features, np.ndarray):
            features = torch.tensor(features, dtype=torch.float32)
        
        # Normalize features to [-pi, pi] for angle encoding
        features = torch.clamp(features, -np.pi, np.pi)
        
        # Run quantum circuit
        output = self.qnode(features, self.weights)
        
        # Convert to tensor if needed
        if not isinstance(output, torch.Tensor):
            output = torch.tensor(output, dtype=torch.float32)
        
        return output
    
    def predict(self, features):
        """
        Predict image source class.
        
        Args:
            features: Input feature vector
            
        Returns:
            Predicted class index (0: satellite, 1: drone, 2: wall_mounted)
        """
        with torch.no_grad():
            output = self.forward(features)
            
            # Use first 3 qubits for 3-class classification
            # Map expectation values to probabilities
            probs = torch.softmax(output[:3], dim=0)
            predicted_class = torch.argmax(probs).item()
            
            return predicted_class, probs.numpy()
    
    def get_parameters(self):
        """Get trainable parameters."""
        return self.weights
    
    def set_parameters(self, params):
        """Set parameters (for loading trained model)."""
        with torch.no_grad():
            self.weights.data = torch.tensor(params, dtype=torch.float32)


class HybridQuantumClassical(nn.Module):
    """
    Hybrid quantum-classical model wrapper for PyTorch training.
    """
    
    def __init__(self, n_qubits=4, n_layers=2):
        super().__init__()
        self.vqc = VQCClassifier(n_qubits=n_qubits, n_layers=n_layers)
        
        # Classical post-processing layer
        self.classical_layer = nn.Linear(n_qubits, 3)
    
    def forward(self, features):
        """Forward pass."""
        # Quantum part
        quantum_output = self.vqc.forward(features)
        
        # Classical post-processing
        output = self.classical_layer(quantum_output)
        
        return output
    
    def predict(self, features):
        """Predict class."""
        with torch.no_grad():
            output = self.forward(features)
            probs = torch.softmax(output, dim=0)
            predicted_class = torch.argmax(probs).item()
            return predicted_class, probs.numpy()

