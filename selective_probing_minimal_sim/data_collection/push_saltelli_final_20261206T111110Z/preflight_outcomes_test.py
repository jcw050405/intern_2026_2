from push_outcomes import approved_outcome

base = dict(J=None, task_executed=True, input_verified=True)
assert approved_outcome(dict(base, status='numerical_invalid', error="FloatingPointError('Observed tetrahedron inversion')"))
assert approved_outcome(dict(base, status='physical_stop', failure_reason='robot_environment_contact'))
assert approved_outcome(dict(base, status='physical_stop', failure_reason='release_not_observed'))
assert approved_outcome(dict(base, status='completed', J=0.0), valid_score=True)
assert not approved_outcome(dict(base, status='physical_stop', failure_reason='other'))
assert not approved_outcome(dict(base, status='interrupted_episode'))
assert not approved_outcome(dict(base, status='numerical_invalid', error="FloatingPointError('Observed tetrahedron inversion')", task_executed=False))
assert not approved_outcome(dict(base, status='completed', J=0.0), valid_score=False)
