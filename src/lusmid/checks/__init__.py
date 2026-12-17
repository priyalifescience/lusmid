"""Importing this package registers every implemented check."""
from . import p1_package, p1_tables, p1_values, p1_hashes, p1_croissant, p1_card, p2_gmp_l1  # noqa: F401
# Level 2 (Stage 2): one module per build part; see build/STAGE2_DESIGN.md
from . import (l2_provenance, l2_quality, l2_versions, l2_catalogue, l2_pointers,  # noqa: F401
               l2_gmp_alcoa, l2_gmp_records, l2_profiles)
# Level 3 (Stage 3): one module per builder; see build/STAGE3_DESIGN.md
from . import l3_use, l3_data, l3_splits, l3_model  # noqa: F401
# Safety of the content (17 Dec 2026, after the real-data test): hidden text, formulas, credentials, e-mail addresses
from . import p1_safety  # noqa: F401
# Module C (Stage 4): one module per builder; see build/STAGE4_DESIGN.md
from . import l3c_custody, l3c_test, l3c_change  # noqa: F401
