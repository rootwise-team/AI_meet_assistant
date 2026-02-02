import os
import json
import logging
from deepgram import DeepgramClient

logger = logging.getLogger(__name__)

def transcribe_audio(api_key: str, audio_path: str, output_dir: str, language: str = None) -> bool:
    """
    Transcribe audio file using Deepgram API (SDK v5.x).

    Args:
        api_key: Deepgram API key
        audio_path: Path to audio file (mp3)
        output_dir: Directory to save transcription results
        language: Language code (e.g. "ru", "en") or None for auto-detect

    Returns:
        True if successful, False otherwise
    """
    if not os.path.exists(audio_path):
        logger.error(f"Audio file not found: {audio_path}")
        return False

    os.makedirs(output_dir, exist_ok=True)

    try:
        # Initialize Deepgram client with API key
        client = DeepgramClient(api_key=api_key)

        # Read audio file
        logger.info(f"Starting transcription of {audio_path}...")
        with open(audio_path, 'rb') as audio:
            audio_data = audio.read()

        # Transcribe using SDK v5.x API
        transcribe_options = {
            "model": "nova-2",
            "smart_format": True,
            "diarize": True,
        }
        if language:
            transcribe_options["language"] = language
        else:
            transcribe_options["detect_language"] = True

        response = client.listen.v1.media.transcribe_file(
            request=audio_data,
            **transcribe_options
        )

        # Extract transcript
        transcript = response.results.channels[0].alternatives[0].transcript

        # Save plain text transcription
        txt_path = os.path.join(output_dir, "transcription.txt")
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write(transcript)
        logger.info(f"Saved transcription to {txt_path}")

        # Save full response as JSON
        json_path = os.path.join(output_dir, "transcription.json")
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump({
                "audio_file": audio_path,
                "transcription": transcript,
                "word_count": len(transcript.split()),
            }, f, ensure_ascii=False, indent=2)
        logger.info(f"Saved JSON to {json_path}")

        logger.info(f"Transcription completed: {len(transcript.split())} words")
        return True

    except Exception as e:
        logger.error(f"Transcription error: {str(e)}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        return False


if __name__ == "__main__":
    import sys
    import argparse

    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

    parser = argparse.ArgumentParser(description="Transcribe audio using Deepgram")
    parser.add_argument('--api-key', required=True, help="Deepgram API key")
    parser.add_argument('--audio', required=True, help="Path to audio file")
    parser.add_argument('--output', required=True, help="Output directory")
    args = parser.parse_args()

    success = transcribe_audio(args.api_key, args.audio, args.output)
    sys.exit(0 if success else 1)
