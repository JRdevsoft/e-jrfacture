import os
import shutil
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parents[1]
odoo_root = project_root / ".runtime" / "odoo"

if os.name == "nt":
    pg_config = shutil.which("pg_config")
    if pg_config is None:
        raise RuntimeError("PostgreSQL bin directory must be on PATH before starting Odoo.")
    _postgres_dll_directory = os.add_dll_directory(str(Path(pg_config).resolve().parent))

sys.path.insert(0, str(odoo_root))
sys.argv[0] = str(odoo_root / "odoo-bin")

import odoo.cli

odoo.cli.main()
