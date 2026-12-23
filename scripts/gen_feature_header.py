"""dsp_ml/features.py → firmware/src/stat_feature_names.h (öznitelik sırası tek kaynaktan)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dsp_ml.features import FEATURE_NAMES, FEATURE_SCHEMA_VERSION  # noqa: E402

lines = ["/* OTOMATİK ÜRETİLDİ: scripts/gen_feature_header.py — elle düzenlemeyin. */",
         "#ifndef STAT_FEATURE_NAMES_H", "#define STAT_FEATURE_NAMES_H", "",
         f"#define STAT_FEATURE_SCHEMA_VERSION {FEATURE_SCHEMA_VERSION}",
         f"#define STAT_N_FEATURES {len(FEATURE_NAMES)}", "", "enum stat_feature_idx {"]
lines += [f"    SF_{n.upper()} = {k}," for k, n in enumerate(FEATURE_NAMES)]
lines += ["};", "", "static const char *const STAT_FEATURE_NAMES[STAT_N_FEATURES] = {"]
lines += [f'    "{n}",' for n in FEATURE_NAMES]
lines += ["};", "", "#endif", ""]
(ROOT / "firmware/src/stat_feature_names.h").write_text("\n".join(lines))
print("yazıldı:", len(FEATURE_NAMES), "öznitelik")
