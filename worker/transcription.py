import os
import json
import logging
from deepgram import DeepgramClient, PrerecordedOptions, FileSource

logger = logging.getLogger(__name__)

def transcribe_audio(api_key: str, audio_path: str, output_dir: str) -> bool:
    """
    Transcribe audio file using Deepgram API.

    Args:
        api_key: Deepgram API key
        audio_path: Path to audio file (mp3)
        output_dir: Directory to save transcription results

    Returns:
        True if successful, False otherwise
    """
    if not os.path.exists(audio_path):
        logger.error(f"Audio file not found: {audio_path}")
        return False

    os.makedirs(output_dir, exist_ok=True)

    try:
        # Initialize Deepgram client
        deepgram = DeepgramClient(api_key)

        # Read audio file
        with open(audio_path, 'rb') as audio:
            buffer_data = audio.read()

        payload: FileSource = {
            "buffer": buffer_data,
        }

        options = PrerecordedOptions(
            punctuate=True,
            language="ru",
            model="nova-2",
            detect_language=True,
            smart_format=True,
            diarize=True,
        )

        logger.info(f"Starting transcription of {audio_path}...")
        response = deepgram.listen.rest.v("1").transcribe_file(payload, options)
        response_dict = response.to_dict()

        # Save full API response
        full_response_path = os.path.join(output_dir, "deepgram_response.json")
        with open(full_response_path, 'w', encoding='utf-8') as f:
            json.dump(response_dict, f, ensure_ascii=False, indent=2)
        logger.info(f"Saved full response to {full_response_path}")

        # Extract transcription text
        if 'results' in response_dict and 'channels' in response_dict['results']:
            channels = response_dict['results']['channels']

            full_text = ""
            for channel in channels:
                for alternative in channel.get('alternatives', []):
                    full_text += alternative.get('transcript', '') + " "

            full_text = full_text.strip()

            # Save plain text transcription
            txt_path = os.path.join(output_dir, "transcription.txt")
            with open(txt_path, 'w', encoding='utf-8') as f:
                f.write(full_text)
            logger.info(f"Saved transcription to {txt_path}")

            # Save structured JSON
            structured_data = {
                "audio_file": audio_path,
                "transcription": full_text,
                "confidence": channels[0].get('alternatives', [{}])[0].get('confidence', 0) if channels else 0,
                "word_count": len(full_text.split()),
                "metadata": response_dict.get('metadata', {})
            }

            json_path = os.path.join(output_dir, "transcription.json")
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(structured_data, f, ensure_ascii=False, indent=2)
            logger.info(f"Saved structured data to {json_path}")

            logger.info(f"Transcription completed: {len(full_text.split())} words")
            return True
        else:
            logger.error("No transcription results in response")
            return False

    except Exception as e:
        logger.error(f"Transcription error: {str(e)}")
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
