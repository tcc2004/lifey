import requests

from django.conf import settings


def generate_lifey_answer(prompt, context=""):
    from core.ai.prompts import build_lifey_system_prompt

    api_key = getattr(settings, "GEMINI_API_KEY", "")

    if not api_key:
        raise ValueError("Chưa cấu hình Gemini API Key.")

    model = getattr(
        settings,
        "GEMINI_MODEL",
        "gemini-3-flash-preview"
    )

    url = (
        "https://generativelanguage.googleapis.com/"
        f"v1beta/models/{model}:generateContent"
    )

    system_prompt = build_lifey_system_prompt(context)

    response = requests.post(
        url,
        params={"key": api_key},
        json={
            "systemInstruction": {
                "parts": [
                    {"text": system_prompt}
                ]
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.7,
                "topP": 0.9,
                "maxOutputTokens": 800
            }
        },
        timeout=45
    )

    response.raise_for_status()

    payload = response.json()
    candidates = payload.get("candidates") or []

    if not candidates:
        raise ValueError("Gemini không trả về kết quả.")

    parts = candidates[0].get("content", {}).get("parts", [])

    answer = "".join(
        part.get("text", "")
        for part in parts
        if part.get("text")
    ).strip()

    if not answer:
        raise ValueError("Gemini không trả về nội dung.")

    return answer