"""Download/initialise both models once (called by setup.sh)."""
import sys
from .detect import Models

if __name__ == "__main__":
    model = sys.argv[1] if len(sys.argv) > 1 else "Ateeqq/ai-vs-human-image-detector"
    Models(model, "cpu").warmup()
    print("models ready:", model, "+ NudeNet")
