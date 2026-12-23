"""Run existing suite with legacy generated XML redirected into this validation."""
import sys,unittest
from pathlib import Path
out=Path(__file__).resolve().parent
root=out.parents[1]
sys.path.insert(0,str(root/'minimal_scene'))
import build_piper_scene as scene
original=scene.build_scene
models=(out/'regression_models').resolve()
def isolated_build(robot,config,output):
    output=Path(output)
    if output.resolve().parent==(root/'minimal_scene/model').resolve():output=models/output.name
    return original(robot,config,output)
scene.build_scene=isolated_build
suite=unittest.defaultTestLoader.discover(str(root/'minimal_scene'),pattern='test_*.py')
result=unittest.TextTestRunner(verbosity=1).run(suite)
raise SystemExit(not result.wasSuccessful())
