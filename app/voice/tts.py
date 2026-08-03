"""
تبدیل متن به گفتار فارسی با Edge-TTS
"""

import edge_tts
import asyncio
import os
from pathlib import Path

VOICE = os.getenv("TTS_VOICE", "fa-IR-DilaraNeural")


async def text_to_speech(text: str, output_file: str = "output.mp3") -> str:
    """
    متن فارسی را به فایل صوتی تبدیل می‌کند.
    """
    communicate = edge_tts.Communicate(text, VOICE)
    await communicate.save(output_file)
    return output_file


def speak(text: str, output_file: str = "data/response.mp3") -> str:
    """نسخه همگام برای استفاده آسان"""
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(text_to_speech(text, output_file))
    return output_file


if __name__ == "__main__":
    speak("سلام، من دستیار هوشمند بازرگانی شرکت پارس فولاد سبزوار هستم.")
    print("فایل صوتی ساخته شد.")
