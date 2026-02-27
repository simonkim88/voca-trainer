import logging
import os
import edge_tts
import uuid

logger = logging.getLogger(__name__)

class TTSService:
    """
    Handles Text-to-Speech generation using edge-tts (Microsoft Edge Neural TTS).
    """
    
    def __init__(self, output_dir: str = "static/audio"):
        self.output_dir = output_dir
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir, exist_ok=True)
            
    async def generate_audio(self, text: str, voice: str = "en-US-ChristopherNeural") -> str:
        """
        Generates TTS audio file for the given text.
        Returns the filename (relative to static/).
        """
        try:
            filename = f"tts_{uuid.uuid4()}.mp3"
            filepath = os.path.join(self.output_dir, filename)
            
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(filepath)
            
            return filename
        except Exception as e:
            logger.error("TTS Generation Error: %s", e)
            raise e

    def get_voice_for_language(self, language: str) -> str:
        """Returns the best neural voice for the given language code."""
        voices = {
            'en': 'en-US-ChristopherNeural', # Male, storytelling
            'ja': 'ja-JP-NanamiNeural',    # Female, clear
            'zh': 'zh-CN-XiaoxiaoNeural',  # Female, clear
            'ko': 'ko-KR-SunHiNeural'      # Female (just in case)
        }
        return voices.get(language, 'en-US-ChristopherNeural')
