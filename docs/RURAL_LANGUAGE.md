# Stage 5: enhanced rural language agent

## Free local setup (Windows, optional)
Activate existing venv in services/api. Install:
    python -m pip install -r requirements-speech.txt

Explicitly download the multilingual model to D: only when ready:
    $env:HF_HOME="D:\dev-cache\huggingface"
    hf download Systran/faster-whisper-small --local-dir D:\dev-cache\models\faster-whisper-small

Model card: https://huggingface.co/Systran/faster-whisper-small (MIT listed); runtime https://github.com/SYSTRAN/faster-whisper. Do not use an English-only .en checkpoint. Record exact resolved model revision and hashes before reproducible evaluation. In existing private services/api/.env add:
    SPEECH_MODEL_DIR=D:/dev-cache/models/faster-whisper-small

Restart FastAPI. No API key needed. If disabled or dependencies/model unavailable, typing remains functional; errors are explicit. Inference is synchronous inside a bounded threadpool slot; production deployment would need stronger worker isolation and a hard execution timeout. Audio bytes are not persisted. Reverse proxy should enforce body size and request deadlines too.

## Workflow
Customer selects language, records a short microphone clip (localhost/HTTPS) or uploads audio, explicitly transcribes, edits text, generates proposal and chooses exact SKUs. No stock changes from ASR. Example: Eradu kg rice matte one litre oil beku. Grammar supports en/kn/hi/te aliases, common numbers/units; unsupported words, brands and negation require clarification. Selected-language ASR is not automatic language identification; auto mode is used by merchant voice and evaluation. Browser TTS uses a matching installed local voice only and falls back to text if absent.

Merchant selects stock item, records or uploads, reviews transcript, interprets a draft (e.g., add stock 2 kg, sell 2 kg, check stock, review reorder). Draft requires matching selected inventory unit and explicit physical stock confirmation in existing form; batch/cost/expiry still entered manually. Arbitrary correction commands are not implemented.

## Real evaluation
Collect consented recordings or suitably licensed speech with matched reference transcript, exact intent entities, pseudonymous speaker ID, language, code-mixed flag, provenance and license/consent. Separate speakers across train/validation/test. Never publish personal recordings without consent. Template: ml/datasets/speech_manifest_template.jsonl (empty placeholder not a real sample; replace with actual rows).
From services/api:
    python -m app.modules.language.evaluate D:/dev-cache/data/speech/test.jsonl --model-dir D:/dev-cache/models/faster-whisper-small --output D:/dev-cache/results/speech_metrics.json

Report WER, CER, entity F1, exact intent, language accuracy and latency. No real audio data or metrics have been generated. Add separate quantity/unit accuracy and compare regional alias vs baseline in Stage 14.
