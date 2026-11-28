"""Opt-in local CPU speech recognition. No hosted inference and no automatic downloads."""
import io
import math
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore

MAX_BYTES=5*1024*1024
MAX_SECONDS=30
RATE=16000
LANGUAGES=('en','kn','hi','te')
SLOT=BoundedSemaphore(1)
# Strict container and codec allowlist; input is a byte buffer, never a URL/path.
FORMATS={'wav','mp3','ogg','matroska','webm','mov','mp4','m4a','3gp','3g2','mj2','flac','aac'}
CODECS={'pcm_s16le','pcm_s24le','pcm_s32le','pcm_f32le','pcm_u8','opus','vorbis','aac','mp3','flac','alac'}

class SpeechError(Exception):
    def __init__(self,status,message):
        self.status=status;self.message=message;super().__init__(message)

def decode_audio(data):
    if not data or len(data)>MAX_BYTES:raise SpeechError(413,'Audio must be nonempty and at most 5 MiB')
    try:
        import av
        import numpy as np
    except ImportError as e:raise SpeechError(503,'Local speech dependencies are not installed') from e
    chunks=[];samples=0
    try:
        with av.open(io.BytesIO(data),mode='r',options={'probesize':'1048576','analyzeduration':'2000000'}) as container:
            if not set(container.format.name.split(',')) & FORMATS:
                raise SpeechError(415,'Unsupported audio format')
            if len(container.streams.audio)!=1 or container.streams.video:
                raise SpeechError(415,'Upload a single audio track, not a video')
            stream=container.streams.audio[0]
            if stream.codec_context.name not in CODECS or not 1<=stream.codec_context.channels<=2:
                raise SpeechError(415,'Unsupported audio codec or channel count')
            if container.duration and container.duration>MAX_SECONDS*1000000:
                raise SpeechError(413,'Audio exceeds 30 seconds')
            resampler=av.AudioResampler(format='s16',layout='mono',rate=RATE)
            def add(frames):
                nonlocal samples
                for f in frames:
                    samples+=f.samples
                    if samples>MAX_SECONDS*RATE:raise SpeechError(413,'Audio exceeds 30 seconds')
                    chunks.append(f.to_ndarray().reshape(-1))
            for frame in container.decode(stream):
                add(resampler.resample(frame))
            add(resampler.resample(None))
        if samples<RATE//4:raise SpeechError(422,'Audio is too short')
        wave=np.concatenate(chunks).astype(np.float32)/32768.0
        if not np.isfinite(wave).all() or float(np.max(np.abs(wave)))<0.001:
            raise SpeechError(422,'No audible signal detected')
        return wave
    except SpeechError:raise
    except Exception as e:raise SpeechError(415,'Audio could not be decoded') from e

@lru_cache(maxsize=1)
def load_model(directory):
    path=Path(directory).expanduser()
    if not path.is_dir() or not all((path/name).is_file() for name in ('model.bin','config.json','tokenizer.json')):
        raise SpeechError(503,'Local multilingual Whisper model is not configured')
    try:
        from faster_whisper import WhisperModel
        model=WhisperModel(str(path.resolve()),device='cpu',compute_type='int8',cpu_threads=4,num_workers=1,local_files_only=True)
        if not set(LANGUAGES).issubset(model.supported_languages):
            raise SpeechError(503,'Configure a multilingual model, not an English-only model')
        return model
    except SpeechError:raise
    except ImportError as e:raise SpeechError(503,'Install optional speech dependencies') from e
    except Exception as e:raise SpeechError(503,'Local speech model failed to initialize') from e

def transcribe(data,directory,language='auto'):
    if language not in (*LANGUAGES,'auto'):raise SpeechError(422,'Unsupported language')
    if not SLOT.acquire(blocking=False):raise SpeechError(429,'Speech engine busy; retry shortly')
    try:
        wave=decode_audio(data)
        model=load_model(directory)
        try:
            segments,info=model.transcribe(wave,language=None if language=='auto' else language,
                task='transcribe',beam_size=3,temperature=0.0,condition_on_previous_text=False,
                vad_filter=True,vad_parameters={'min_silence_duration_ms':500},without_timestamps=True)
            transcript=' '.join(s.text.strip() for s in segments).strip()
        except Exception as e:raise SpeechError(503,'Speech inference failed; use typed input') from e
        if not transcript:raise SpeechError(422,'No speech recognized; try again or type the request')
        if len(transcript)>2000:raise SpeechError(422,'Transcript too long')
        lang=info.language
        probability=float(info.language_probability)
        return {'text':transcript,'language':lang,'language_probability':probability if math.isfinite(probability) else None,
                'language_selection':'detected' if language=='auto' else 'user_selected',
                'supported_language':lang in LANGUAGES,'duration_seconds':round(len(wave)/RATE,2),
                'requires_review':True,'model':'local faster-whisper (configured checkpoint)'}
    finally:SLOT.release()
