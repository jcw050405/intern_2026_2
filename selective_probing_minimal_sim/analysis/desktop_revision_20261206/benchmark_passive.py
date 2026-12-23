"""Measure actual passive window swaps and profile updates without changing the replay."""
import cProfile
import ctypes
import importlib.util
from pathlib import Path
import pstats
import sys

import glfw

shim = ctypes.CDLL(str(Path(__file__).with_name('measure_swaps.so')))
original_handle = glfw._glfw._handle
glfw._glfw._handle = shim._handle
from mujoco import viewer
glfw._glfw._handle = original_handle
source, episode, seconds = sys.argv[1:]
spec = importlib.util.spec_from_file_location('bench_replay', source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
profile = cProfile.Profile()
profile.runcall(module.replay, episode, float(seconds))
pstats.Stats(profile).strip_dirs().sort_stats('cumulative').print_stats(36)
