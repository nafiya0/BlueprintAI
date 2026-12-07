import os
import re
import json
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()


class GeminiClient:

    def __init__(self):

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("Gemini API key not found.")

        self.client = genai.Client(api_key=api_key)

        self.model = os.getenv(
            "GEMINI_MODEL",
            "gemini-2.5-flash-lite"
        )

    def clean_response(self, response_text):

        if not response_text:
            raise ValueError("Gemini returned an empty response.")

        text = response_text.strip()

        # Remove Markdown JSON code fences.
        text = re.sub(
            r"^```(?:json)?\s*",
            "",
            text,
            flags=re.IGNORECASE
        )

        text = re.sub(r"\s*```$", "", text)

        # Extract the JSON object if extra text surrounds it.
        start = text.find("{")
        end = text.rfind("}")

        if start == -1 or end == -1 or end < start:
            raise ValueError(
                "Gemini response does not contain a valid JSON object."
            )

        text = text[start:end + 1]

        # Remove trailing commas before closing braces or brackets.
        text = re.sub(
            r",\s*([}\]])",
            r"\1",
            text
        )

        return text

    def generate_response(
        self,
        system_prompt,
        user_prompt,
        max_tokens=2000
    ):

        max_retries = 3

        for attempt in range(max_retries):

            try:

                response = self.client.models.generate_content(

                    model=self.model,

                    contents=user_prompt,

                    config=types.GenerateContentConfig(

                        system_instruction=system_prompt,

                        max_output_tokens=max_tokens,

                        temperature=0.3,

                        response_mime_type="application/json"

                    )

                )

                raw_response = response.text

                cleaned_response = self.clean_response(
                    raw_response
                )

                # Validate JSON before returning it to the agent.
                try:
                    json.loads(cleaned_response)

                except json.JSONDecodeError as error:
                    raise ValueError(
                        "Gemini returned invalid JSON after cleaning: "
                        f"{error}. Response excerpt: "
                        f"{cleaned_response[:500]}"
                    ) from error

                return cleaned_response

            except Exception as error:

                error_message = str(error)

                is_temporary = (
                    "503" in error_message
                    or "UNAVAILABLE" in error_message
                )

                if is_temporary and attempt < max_retries - 1:

                    wait_time = 2 ** (attempt + 1)

                    print(
                        f"Gemini overloaded. "
                        f"Retrying in {wait_time} seconds..."
                    )

                    time.sleep(wait_time)

                else:

                    raise RuntimeError(
                        f"Gemini API Error: {error}"
                    ) from error