"""Pluggable TTSProvider interface: Edge-TTS, OpenAI TTS, ElevenLabs, and Mock."""

from __future__ import annotations

import asyncio
import logging
import math
import shutil
import struct
import subprocess
import wave
from abc import ABC, abstractmethod
from pathlib import Path

import httpx

from pipeline.config import Settings

logger = logging.getLogger(__name__)


class TTSProvider(ABC):
    """Abstract text-to-speech provider interface."""

    @abstractmethod
    async def synthesize(self, text: str, output_path: Path) -> Path:
        """Synthesize `text` to an audio file at `output_path` and return it."""


class EdgeTTSProvider(TTSProvider):
    """Free Microsoft Edge neural TTS fallback (great Indian English voices)."""

    def __init__(self, voice: str = "en-IN-PrabhatNeural") -> None:
        self.voice = voice

    async def synthesize(self, text: str, output_path: Path) -> Path:
        import edge_tts

        output_path.parent.mkdir(parents=True, exist_ok=True)
        last_err: Exception | None = None
        for attempt in range(1, 5):
            try:
                communicate = edge_tts.Communicate(text=text, voice=self.voice)
                await communicate.save(str(output_path))
                if output_path.exists() and output_path.stat().st_size > 0:
                    return output_path
            except Exception as exc:
                last_err = exc
                logger.warning(
                    "[tts] Edge-TTS attempt %d/4 failed (%s); retrying...",
                    attempt,
                    exc,
                )
                await asyncio.sleep(1.5 * attempt)
        raise RuntimeError(f"Edge-TTS failed after 4 attempts: {last_err}")


class OpenAITTSProvider(TTSProvider):
    """OpenAI TTS API provider (cost-effective ~$0.015 / 1k chars on tts-1)."""

    def __init__(self, api_key: str, model: str = "tts-1", voice: str = "onyx") -> None:
        if not api_key:
            raise ValueError("OPENAI_API_KEY is required for OpenAITTSProvider.")
        self.api_key = api_key
        self.model = model
        self.voice = voice

    async def synthesize(self, text: str, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        async with httpx.AsyncClient(timeout=180.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/audio/speech",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "voice": self.voice,
                    "input": text,
                    "response_format": "mp3",
                },
            )
            resp.raise_for_status()
            output_path.write_bytes(resp.content)
        return output_path


class ElevenLabsTTSProvider(TTSProvider):
    """ElevenLabs high-expressiveness voiceover provider."""

    def __init__(
        self,
        api_key: str,
        voice_id: str = "pNInz6obpgDQGcFmaJgB",
        model_id: str = "eleven_turbo_v2_5",
    ) -> None:
        if not api_key:
            raise ValueError("ELEVENLABS_API_KEY is required for ElevenLabsTTSProvider.")
        self.api_key = api_key
        self.voice_id = voice_id
        self.model_id = model_id

    async def synthesize(self, text: str, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{self.voice_id}"
        async with httpx.AsyncClient(timeout=180.0) as client:
            resp = await client.post(
                url,
                headers={
                    "xi-api-key": self.api_key,
                    "Accept": "audio/mpeg",
                    "Content-Type": "application/json",
                },
                json={
                    "text": text,
                    "model_id": self.model_id,
                    "voice_settings": {"stability": 0.45, "similarity_boost": 0.78},
                },
            )
            resp.raise_for_status()
            output_path.write_bytes(resp.content)
        return output_path


class MockTTSProvider(TTSProvider):
    """Zero-cost deterministic mock voiceover generator (15.0s pleasant cadence audio)."""

    def __init__(self, duration_sec: float = 15.0) -> None:
        self.duration_sec = duration_sec

    async def synthesize(self, text: str, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_wav = output_path.with_suffix(".tmp.wav")
        sr = 44100
        n = int(sr * self.duration_sec)
        # Soft warm voice-like cadence pulse aligned to ~3s scenes.
        with wave.open(str(tmp_wav), "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            frames = bytearray()
            for i in range(n):
                t = i / sr
                scene_t = t % 3.0
                # Gentle phrase envelope with micro pause between scenes
                phrase_env = 0.0 if scene_t > 2.75 else math.sin(math.pi * (scene_t / 2.75)) ** 0.4
                syllable = 0.55 + 0.45 * math.sin(2.0 * math.pi * 4.2 * t)
                # Warm low-mid fundamental so it stays subtle beneath SFX & BGM
                f0 = 165.0 + 18.0 * math.sin(2.0 * math.pi * 0.7 * t)
                sig = (
                    0.55 * math.sin(2.0 * math.pi * f0 * t)
                    + 0.25 * math.sin(2.0 * math.pi * f0 * 2.0 * t)
                ) * phrase_env * syllable * 0.14
                frames.extend(struct.pack("<h", int(max(-1.0, min(1.0, sig)) * 32767)))
            wf.writeframes(bytes(frames))

        ffmpeg = shutil.which("ffmpeg")
        if output_path.suffix.lower() == ".mp3" and ffmpeg:
            subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-i",
                    str(tmp_wav),
                    "-codec:a",
                    "libmp3lame",
                    "-qscale:a",
                    "5",
                    str(output_path),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            tmp_wav.unlink(missing_ok=True)
        else:
            shutil.move(str(tmp_wav), str(output_path))
        return output_path


def build_tts_provider(
    settings: Settings,
    *,
    mock: bool = False,
    mock_duration_sec: float = 15.0,
) -> TTSProvider:
    if mock or settings.tts_provider == "mock":
        return MockTTSProvider(duration_sec=mock_duration_sec)
    if settings.tts_provider == "openai":
        return OpenAITTSProvider(
            api_key=settings.openai_api_key,
            model=settings.openai_tts_model,
            voice=settings.openai_tts_voice,
        )
    if settings.tts_provider == "elevenlabs":
        return ElevenLabsTTSProvider(
            api_key=settings.elevenlabs_api_key,
            voice_id=settings.elevenlabs_voice_id,
            model_id=settings.elevenlabs_model_id,
        )
    return EdgeTTSProvider(voice=settings.edge_tts_voice)
