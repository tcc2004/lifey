from .personality import LIFEY_PERSONALITY
from .knowledge import LIFEY_KNOWLEDGE
from .safety import LIFEY_SAFETY


def build_lifey_system_prompt(context=""):
    return f"""
{LIFEY_PERSONALITY}

{LIFEY_KNOWLEDGE}

{LIFEY_SAFETY}

DỮ LIỆU THỰC TẾ CỦA NGƯỜI DÙNG:

{context}
"""