"""Reuse the existing direct Sobol pipeline; write only this resume session's analysis."""
from pathlib import Path
import sys,importlib.util
WORK=Path(__file__).resolve().parent;OLD=WORK.parent/'lift_push_final_20261122T112342Z'
sys.path.insert(0,str(OLD))
for task in ['lift','push']:
 link=WORK/(task+'_main')
 if not link.is_symlink() and not link.exists():link.symlink_to(OLD/(task+'_main'),target_is_directory=True)
spec=importlib.util.spec_from_file_location('reuse_final_analysis',OLD/'analyze.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.WORK=WORK
if __name__=='__main__':module.main()
