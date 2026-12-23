"""Delegate unchanged CLI: --task, --condition, --estimates JSON, --seed."""
from pathlib import Path
import runpy

if __name__=='__main__':
    runpy.run_path(str(Path(__file__).resolve().parent/'analysis/new_mlp_selection_20261124T111340Z/selector_adapter.py'),run_name='__main__')
