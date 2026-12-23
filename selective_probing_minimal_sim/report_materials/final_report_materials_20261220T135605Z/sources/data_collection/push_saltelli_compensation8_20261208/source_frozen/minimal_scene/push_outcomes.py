"""Recognize valid raw scores and the expressly approved raw-null outcomes."""


def approved_outcome(result, *, valid_score=False):
    if valid_score:
        return True
    if result.get('J') is not None or result.get('episode_J') is not None:
        return False
    if result.get('task_executed') is not True or result.get('input_verified') is not True:
        return False
    if result.get('status') == 'numerical_invalid':
        return result.get('error') == "FloatingPointError('Observed tetrahedron inversion')"
    return result.get('status') == 'physical_stop' and result.get('failure_reason') in {
        'robot_environment_contact', 'release_not_observed',
    }
