"""Portable inference API. Physical units: kg, N/mm, dimensionless properties."""
import importlib.util
from pathlib import Path

MODEL_DIR=Path(__file__).resolve().parent/'analysis/new_mlp_selection_20261124T111340Z'
spec=importlib.util.spec_from_file_location('_deployed_selector_adapter',MODEL_DIR/'selector_adapter.py')
adapter=importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)
ActionSelector=adapter.ActionSelector


def select_action(task,condition,estimates=None,seed=20261124):
    """No hardware access; return the unchanged selector's full result dictionary.

    Use this function to retain the deployed seed by default. The original
    ActionSelector.select method has historical default seed20261117, so calls
    to that low-level method must explicitly pass seed20261124.
    """
    return ActionSelector(task).select(condition,{} if estimates is None else estimates,seed=seed)
