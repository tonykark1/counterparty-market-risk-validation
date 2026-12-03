"""Fetch pinned upstream code and market data, then rebuild all five projects."""
import subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parent
for name in ['fetch_upstream.py','fetch_data.py','project1_market.py','project2_exposure.py','project3_saccr.py','project4_xva.py','project5_frtb.py','extensions.py','library_expansion.py','build_dashboard.py']:
    subprocess.run([sys.executable,str(root/name)],cwd=root,check=True)
print('All five projects rebuilt. The XLSX is a separately verified formula artifact; Python inputs are refreshed in workbook_inputs.json.')
