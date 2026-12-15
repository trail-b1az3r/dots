// Shared defaults + exclusion list (loaded by background, content, options, popup).
var AIBLOCK_DEFAULTS = {
  enabled: true,
  blockAI: true,
  blockNSFW: true,
  aiThreshold: 0.8,
  nsfwThreshold: 0.45,
  nsfwMode: "boxes",          // boxes: censor just the regions | image: replace the whole image
  minSize: 96,                // CSS px; smaller images/icons are skipped
  hidePending: false,         // hide images until they have been checked
  colorSource: "page",        // page: background around the element | edge: the image's own border colour
  extraExcluded: "",          // one host per line
  aiModel: "Ateeqq/ai-vs-human-image-detector",
  nsfwClasses: "FEMALE_BREAST_EXPOSED,FEMALE_GENITALIA_EXPOSED,MALE_GENITALIA_EXPOSED,BUTTOCKS_EXPOSED,ANUS_EXPOSED"
};

// Never filtered.
var AIBLOCK_EXCLUDED = ["huggingface.co", "hf.co", "hf.space", "discord.com", "discordapp.com", "discordapp.net", "discord.gg", "discord.media"];

function aiblockHostExcluded(host, extra) {
  host = (host || "").toLowerCase();
  var list = AIBLOCK_EXCLUDED.concat((extra || "").split(/\s+/).filter(Boolean).map(function (s) { return s.toLowerCase(); }));
  return list.some(function (d) { return host === d || host.endsWith("." + d); });
}
