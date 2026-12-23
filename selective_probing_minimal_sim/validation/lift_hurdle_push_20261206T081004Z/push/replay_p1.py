"""Open the native recorded-episode Viewer with the verified P1 score provider."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
NATIVE = HERE.parents[2] / 'minimal_scene'
LOCAL_SPEC = HERE / 'source/minimal_scene/research_spec.py'
sys.path.insert(0, str(NATIVE))
from replay_score_overlay import PUSH_SCORE_VERSIONS


def score_function(path):
    module = ast.parse(path.read_text())
    return next(ast.dump(node) for node in module.body
                if isinstance(node, ast.FunctionDef) and node.name == 'push_score')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def register_score_provider(episode):
    """Register the recorded file's hash after checking exact score-function identity."""
    record = json.loads((episode / 'provenance.json').read_text())
    actual_hash = digest(LOCAL_SPEC)
    if record['sources']['research_spec.py'] != actual_hash:
        raise ValueError(f'{episode}: recorded score source differs from archived source')
    standard_source = NATIVE / 'research_spec.py'
    if digest(standard_source) not in PUSH_SCORE_VERSIONS:
        raise ValueError('The current main source is outside the native Push formula allowlist')
    if score_function(LOCAL_SPEC) != score_function(standard_source):
        raise ValueError('P1 and the recognized native Push score implementations differ')
    # The 61-character entry for the old stress pilot in the native file omits
    # three hex digits. Register the actual recorded hash for this process only.
    PUSH_SCORE_VERSIONS.add(actual_hash)
    return actual_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('episodes', nargs='+', type=Path)
    parser.add_argument('--smoke-seconds', type=float, default=0.)
    args = parser.parse_args()
    if len(args.episodes) == 1:
        episode = args.episodes[0].resolve()
        register_score_provider(episode)
        native_script = NATIVE / 'replay_episode.py'
        sys.argv = [str(native_script), str(episode), '--smoke-seconds', str(args.smoke_seconds)]
        runpy.run_path(str(native_script), run_name='__main__')
    else:
        for episode in args.episodes:
            subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), str(episode),
                            '--smoke-seconds', str(args.smoke_seconds)], check=True)


if __name__ == '__main__':
    main()
