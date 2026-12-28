import argparse
from core import viewer
from core.config import OVERRIDE

p = argparse.ArgumentParser()
p.add_argument("--llm", choices=["gemini", "groq"])
p.add_argument("--tts", choices=["default", "fish"])
OVERRIDE.update({k: v for k, v in vars(p.parse_args()).items() if v})
viewer.start()
