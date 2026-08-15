import os
import json
import numpy as np
from PIL import Image

try:
    import tflite_runtime.interpreter as tflite
except ImportError:
    try:
        import tensorflow as tf
        tflite = tf.lite
    except ImportError:
        raise ImportError("tflite-runtime atau tensorflow harus di-install untuk menjalankan inferensi.")

import xgboost as xgb

class SmartBinClassifier:
    def __init__(self, config_path="raspberry_pi/config.json"):
        # Load config
        with open(config_path, "r") as f:
            self.config = json.load(f)
            
        self.mode = self.config["model"]["active_mode"]
        self.classes = self.config["model"]["classes"]
        self.img_size = tuple(self.config["model"]["img_size"])
        self.confidence_threshold = self.config["model"]["confidence_threshold"]
        
        print(f"[AI Engine] Menggunakan mode: {self.mode.upper()}")
        
        if self.mode == "hybrid":
            # Load Feature Extractor (TFLite)
            fe_path = self.config["model"]["feature_extractor_path"]
            print(f"[AI Engine] Loading Feature Extractor: {fe_path}")
            self.interpreter = tflite.Interpreter(model_path=fe_path)
            self.interpreter.allocate_tensors()
            
            # Load XGBoost Classifier
            xgb_path = self.config["model"]["xgb_classifier_path"]
            print(f"[AI Engine] Loading XGBoost Classifier: {xgb_path}")
            self.xgb_model = xgb.XGBClassifier()
            self.xgb_model.load_model(xgb_path)
            
        elif self.mode == "baseline":
            # Load CNN Baseline (TFLite)
            cnn_path = self.config["model"]["cnn_baseline_path"]
            print(f"[AI Engine] Loading CNN Baseline: {cnn_path}")
            self.interpreter = tflite.Interpreter(model_path=cnn_path)
            self.interpreter.allocate_tensors()
            
        else:
            raise ValueError(f"Mode model tidak dikenal: {self.mode}")
            
        # Get input & output details
        self.input_details = self.interpreter.get_input_details()
        self.output_details = self.interpreter.get_output_details()
        
        # Check if model is INT8 Quantized
        self.is_int8 = self.input_details[0]['dtype'] == np.int8
        self.input_quant_params = self.input_details[0]['quantization'] if self.is_int8 else None
        
        print(f"[AI Engine] Model Quantized (INT8): {self.is_int8}")

    def preprocess_image(self, pil_image):
        """Mengubah gambar PIL menjadi numpy array yang ter-preprocess."""
        img = pil_image.convert("RGB").resize(self.img_size)
        arr = np.array(img, dtype=np.float32)
        arr = (arr / 127.5) - 1.0  # Normalisasi MobileNetV2 (-1 hingga 1)
        arr = np.expand_dims(arr, axis=0)

        if self.is_int8 and self.input_quant_params is not None:
            scale, zero_point = self.input_quant_params
            if scale == 0:
                scale = 1.0
            arr = (arr / scale + zero_point).astype(np.int8)

        return arr

    def predict(self, pil_image):
        """
        Melakukan prediksi terhadap objek sampah.
        Mengembalikan: (label_kelas, confidence_score) atau (None, 0.0) jika di bawah threshold.
        """
        try:
            # Preprocess
            input_data = self.preprocess_image(pil_image)
            
            # Run TFLite Interpreter
            self.interpreter.set_tensor(self.input_details[0]['index'], input_data)
            self.interpreter.invoke()
            
            if self.mode == "hybrid":
                # Get Feature Vector
                features = self.interpreter.get_tensor(self.output_details[0]['index'])
                features_flat = features.reshape(1, -1)
                
                # Predict Probabilities using XGBoost
                probs = self.xgb_model.predict_proba(features_flat)[0]
            else:
                # Direct CNN Predict
                output_data = self.interpreter.get_tensor(self.output_details[0]['index'])[0]
                
                # Dequantize output if necessary
                if self.output_details[0]['dtype'] == np.int8:
                    scale, zero_point = self.output_details[0]['quantization']
                    probs = (output_data.astype(np.float32) - zero_point) * scale
                else:
                    probs = output_data
            
            # Find class with max probability
            class_idx = np.argmax(probs)
            confidence = float(probs[class_idx])
            class_name = self.classes[class_idx]
            
            print(f"[AI Inference] Deteksi: {class_name} | Confidence: {confidence:.4f}")
            
            if confidence >= self.confidence_threshold:
                return class_name, confidence
            else:
                print(f"[AI Inference] Deteksi '{class_name}' diabaikan (di bawah threshold {self.confidence_threshold})")
                return "unknown", confidence
                
        except Exception as e:
            print(f"[AI Error] Gagal melakukan inferensi: {e}")
            return "error", 0.0
