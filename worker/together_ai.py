"""Together AI integration module for chat completions"""
import os
import logging
from typing import Optional, List, Dict, Any
from together import Together

logger = logging.getLogger(__name__)

class TogetherAIClient:
    """Client for Together AI chat completions API"""

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Together AI client

        Args:
            api_key: Together AI API key (defaults to TOGETHER_API_KEY env var)
        """
        self.api_key = api_key or os.getenv("TOGETHER_API_KEY")
        if not self.api_key:
            logger.warning("TOGETHER_API_KEY not set - Together AI features will be unavailable")

        self.client: Optional[Together] = None
        if self.api_key:
            try:
                self.client = Together(api_key=self.api_key)
                logger.info("Together AI client initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize Together AI client: {e}")

    def is_available(self) -> bool:
        """Check if Together AI client is available"""
        return self.client is not None

    def generate_summary(
        self,
        transcription_text: str,
        model: str = "meta-llama/Llama-3.3-70B-Instruct-Turbo",
        language: str = "ru"
    ) -> Optional[str]:
        """
        Generate a summary of the transcription text with enhanced structure

        Args:
            transcription_text: Text content from audio transcription
            model: Together AI model to use
            language: Language for summary (ru, en, etc.)

        Returns:
            Generated summary text or None if failed
        """
        if not self.is_available():
            logger.error("Together AI client not available")
            return None

        try:
            system_prompt = f"""You are an expert at summarizing meeting transcripts.
Create a comprehensive and well-structured summary in {language} language.

Include these sections:
1. **Участники (Participants)** - List all mentioned participants
2. **Основные темы (Main Topics)** - Key discussion points
3. **Ключевые решения (Key Decisions)** - Decisions made with details
4. **План действий (Action Items)** - Tasks with owners and deadlines
5. **Ключевые метрики (Key Metrics)** - Numbers, budgets, percentages
6. **Риски (Risks)** - Potential issues mentioned
7. **Следующие шаги (Next Steps)** - Immediate follow-up actions

Format with clear headings and bullet points. Be specific and actionable."""

            user_prompt = f"Please summarize the following meeting transcript:\n\n{transcription_text}"

            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,
                max_tokens=2048
            )

            summary = response.choices[0].message.content
            logger.info(f"Generated summary ({len(summary)} characters)")
            return summary

        except Exception as e:
            logger.error(f"Failed to generate summary: {e}")
            return None

    def extract_action_items(
        self,
        transcription_text: str,
        model: str = "meta-llama/Llama-3.3-70B-Instruct-Turbo",
        language: str = "ru"
    ) -> Optional[str]:
        """
        Extract action items with owners and deadlines

        Args:
            transcription_text: Text content from audio transcription
            model: Together AI model to use
            language: Language for response (ru, en, etc.)

        Returns:
            Extracted action items or None if failed
        """
        if not self.is_available():
            logger.error("Together AI client not available")
            return None

        try:
            system_prompt = f"""You are an expert at extracting action items from meeting transcripts.
Extract all action items, tasks, and commitments mentioned in the transcript in {language} language.

For each action item, include:
- Task description
- Owner/responsible person (if mentioned)
- Deadline (if mentioned)
- Status (if mentioned)

Format as a numbered list. Be specific and include all details."""

            user_prompt = f"Extract action items from the following meeting transcript:\n\n{transcription_text}"

            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,
                max_tokens=1024
            )

            action_items = response.choices[0].message.content
            logger.info(f"Extracted action items ({len(action_items)} characters)")
            return action_items

        except Exception as e:
            logger.error(f"Failed to extract action items: {e}")
            return None

    def analyze_sentiment(
        self,
        transcription_text: str,
        model: str = "meta-llama/Llama-3.3-70B-Instruct-Turbo",
        language: str = "ru"
    ) -> Optional[str]:
        """
        Analyze sentiment and tone of the meeting

        Args:
            transcription_text: Text content from audio transcription
            model: Together AI model to use
            language: Language for response (ru, en, etc.)

        Returns:
            Sentiment analysis or None if failed
        """
        if not self.is_available():
            logger.error("Together AI client not available")
            return None

        try:
            system_prompt = f"""You are an expert at analyzing meeting sentiment and tone.
Analyze the overall sentiment of the meeting in {language} language.

Include:
- Overall tone (positive, neutral, negative, mixed)
- Key emotions expressed
- Conflict or tension points (if any)
- Collaboration level
- Engagement level

Provide specific examples from the transcript to support your analysis."""

            user_prompt = f"Analyze the sentiment and tone of the following meeting transcript:\n\n{transcription_text}"

            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,
                max_tokens=1024
            )

            sentiment = response.choices[0].message.content
            logger.info(f"Analyzed sentiment ({len(sentiment)} characters)")
            return sentiment

        except Exception as e:
            logger.error(f"Failed to analyze sentiment: {e}")
            return None

    def ask_question(
        self,
        transcription_text: str,
        question: str,
        model: str = "meta-llama/Llama-3.3-70B-Instruct-Turbo",
        language: str = "ru"
    ) -> Optional[str]:
        """
        Ask a question about the transcription content

        Args:
            transcription_text: Text content from audio transcription
            question: Question to ask about the content
            model: Together AI model to use
            language: Language for response (ru, en, etc.)

        Returns:
            Answer to the question or None if failed
        """
        if not self.is_available():
            logger.error("Together AI client not available")
            return None

        try:
            system_prompt = f"""You are an expert assistant that answers questions about meeting transcripts.
Provide accurate, helpful answers based on the transcript content.
If the information is not available in the transcript, clearly state that.
Answer in {language} language."""

            user_prompt = f"""Based on the following meeting transcript, answer this question:

Question: {question}

Transcript:
{transcription_text}"""

            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.5,
                max_tokens=1024
            )

            answer = response.choices[0].message.content
            logger.info(f"Generated answer ({len(answer)} characters)")
            return answer

        except Exception as e:
            logger.error(f"Failed to answer question: {e}")
            return None

    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: str = "meta-llama/Llama-3.1-8B-Instruct-Turbo",
        temperature: float = 0.7,
        max_tokens: int = 1024,
        stream: bool = False
    ) -> Optional[str]:
        """
        Generic chat completion method

        Args:
            messages: List of message dicts with 'role' and 'content'
            model: Together AI model to use
            temperature: Sampling temperature (0.0-2.0)
            max_tokens: Maximum tokens to generate
            stream: Whether to stream the response

        Returns:
            Generated response text or None if failed
        """
        if not self.is_available():
            logger.error("Together AI client not available")
            return None

        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=stream
            )

            if stream:
                # Return the stream object for streaming responses
                return response
            else:
                return response.choices[0].message.content

        except Exception as e:
            logger.error(f"Failed to complete chat: {e}")
            return None


# Global client instance
_together_client: Optional[TogetherAIClient] = None


def get_together_client() -> TogetherAIClient:
    """
    Get or create the global Together AI client instance

    Returns:
        TogetherAIClient instance
    """
    global _together_client
    if _together_client is None:
        _together_client = TogetherAIClient()
    return _together_client


def generate_meeting_summary(api_key: str, transcription_path: str, output_dir: str) -> bool:
    """
    Generate meeting summary from transcription file.

    Args:
        api_key: Together AI API key
        transcription_path: Path to transcription.txt file
        output_dir: Directory to save summary

    Returns:
        True if successful, False otherwise
    """
    if not os.path.exists(transcription_path):
        logger.error(f"Transcription file not found: {transcription_path}")
        return False

    # Read transcription
    with open(transcription_path, 'r', encoding='utf-8') as f:
        transcription_text = f.read()

    if not transcription_text.strip():
        logger.warning("Transcription is empty, skipping summary generation")
        return False

    logger.info(f"Generating summary for transcription ({len(transcription_text)} chars)")

    # Initialize client
    client = TogetherAIClient(api_key=api_key)
    if not client.is_available():
        logger.error("Together AI client not available")
        return False

    try:
        # Generate summary
        summary = client.generate_summary(transcription_text)
        if summary:
            summary_path = os.path.join(output_dir, "summary.txt")
            with open(summary_path, 'w', encoding='utf-8') as f:
                f.write(summary)
            logger.info(f"Saved summary to {summary_path}")

        # Extract action items
        action_items = client.extract_action_items(transcription_text)
        if action_items:
            actions_path = os.path.join(output_dir, "action_items.txt")
            with open(actions_path, 'w', encoding='utf-8') as f:
                f.write(action_items)
            logger.info(f"Saved action items to {actions_path}")

        return True

    except Exception as e:
        logger.error(f"Summary generation error: {e}")
        return False


if __name__ == "__main__":
    import sys
    import argparse

    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

    parser = argparse.ArgumentParser(description="Generate meeting summary using Together AI")
    parser.add_argument('--api-key', required=True, help="Together AI API key")
    parser.add_argument('--transcription', required=True, help="Path to transcription.txt")
    parser.add_argument('--output', required=True, help="Output directory")
    args = parser.parse_args()

    success = generate_meeting_summary(args.api_key, args.transcription, args.output)
    sys.exit(0 if success else 1)
