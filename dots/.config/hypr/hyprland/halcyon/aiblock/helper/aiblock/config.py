import os, re
from dataclasses import dataclass, field

DATA_DIR = os.path.expanduser(os.environ.get("AIBLOCK_HOME", "~/.local/share/aiblock"))
CACHE_DIR = os.path.join(DATA_DIR, "models")

DEFAULT_NSFW = "FEMALE_BREAST_EXPOSED,FEMALE_GENITALIA_EXPOSED,MALE_GENITALIA_EXPOSED,BUTTOCKS_EXPOSED,ANUS_EXPOSED"


@dataclass
class Config:
    enabled: bool = True
    block_ai: bool = True
    block_nsfw: bool = True
    interval_ms: int = 1500
    min_region: int = 96
    padding: int = 2
    ai_threshold: float = 0.80
    nsfw_threshold: float = 0.45
    exclude_class: str = r"(?i)(discord|vesktop|webcord|legcord|armcord|equibop|dissent)"
    exclude_title: str = r"(?i)(hugging ?face|huggingface\.co|discord)"
    nsfw_mode: str = "boxes"          # boxes | image
    color_mode: str = "sample"        # sample | fixed
    fixed_color: str = "#1e1e2e"
    device: str = "auto"              # auto | cpu | cuda
    ai_model: str = "Ateeqq/ai-vs-human-image-detector"
    nsfw_classes: str = DEFAULT_NSFW
    suspended: bool = False

    @classmethod
    def from_dict(cls, d: dict) -> "Config":
        c = cls()
        for k, v in d.items():
            if hasattr(c, k):
                cur = getattr(c, k)
                try:
                    setattr(c, k, type(cur)(v) if not isinstance(cur, bool) else bool(v))
                except (TypeError, ValueError):
                    pass
        return c

    def nsfw_set(self) -> set:
        return {s.strip().upper() for s in self.nsfw_classes.split(",") if s.strip()}

    def excluded(self, wclass: str, title: str) -> bool:
        def m(pat, s):
            if not pat:
                return False
            flags = 0
            if pat.startswith("(?i)"):
                pat, flags = pat[4:], re.I
            try:
                return re.search(pat, s or "", flags) is not None
            except re.error:
                return False
        return m(self.exclude_class, wclass) or m(self.exclude_title, title)
