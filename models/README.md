# Wildfire system (models included)

Setup (Windows, in the project folder):
    python -m pip install -r requirements.txt

1. Train the spread model (creates the model files):
    python models/train_model.py

2. Check predictions:
    python models/predict.py

3. Run the web app:
    python serve.py
Open http://127.0.0.1:8000/map

Model files created:
- models/trained_models/spread_model.h5    (final model)
- models/weights/spread_weights.h5          (weights)
- models/weights/spread_weights.pkl         (weights and normalisation)
- models/checkpoints/spread_checkpoint.pkl  (model and metrics)

IMPORTANT: the model learns from simulated fires, not real ones. It is a
prototype. Do not use it for real emergency decisions without validating it
against real fire records and getting approval from fire agencies.
