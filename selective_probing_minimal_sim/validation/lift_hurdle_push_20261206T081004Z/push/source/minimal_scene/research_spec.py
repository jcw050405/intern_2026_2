"""Approved B3–B5 units, domains and scores. No engine side effects."""
import math
import numpy as np

INSERTION_SLOT_WIDTH_RATIO=.95

def insertion_slot_width(object_width):
    if not math.isfinite(object_width) or object_width<=0:raise ValueError('Positive object width required')
    return INSERTION_SLOT_WIDTH_RATIO*object_width

def mass_matches(actual_mass, requested_mass):
    """Allow nine-significant-digit XML serialization, not unit/application errors."""
    return (math.isfinite(actual_mass) and math.isfinite(requested_mass)
            and actual_mass > 0 and requested_mass > 0
            and abs(actual_mass-requested_mass) <= 1e-12+1e-8*abs(requested_mass))

def mass_verification(requested_mass, xml_mass, compiled_mass):
    return dict(requested_kg=requested_mass, xml_kg=xml_mass, compiled_flex_kg=compiled_mass,
                xml_error_kg=xml_mass-requested_mass, compiled_error_kg=compiled_mass-requested_mass,
                tolerance_kg=1e-12+1e-8*abs(requested_mass),
                passed=bool(mass_matches(xml_mass,requested_mass) and mass_matches(compiled_mass,requested_mass)))

PROFILES={
 'squishy':dict(dimensions_xyz_m=[.045,.045,.045],mass_kg=.13275,box_approximation=False,role='core'),
 'silicone_doll':dict(dimensions_xyz_m=[.050,.060,.050],mass_kg=.035,box_approximation=True,role='core'),
 'wood':dict(dimensions_xyz_m=[.050,.050,.050],mass_kg=.07782,box_approximation=False,role='robustness_only'),
}
PROPERTY_BOUNDS=np.array([[.010,.200],[.3,1.],[.1,1.]])  # uniform kg, N/mm, dimensionless
ACTION_BOUNDS={
 'lift':{'grip_force_N':(.3,6.),'height_ratio':(.55,1.),'acceleration_m_s2':(.05,.20)},
 'push':{'speed_m_s':(.01,.05),'height_ratio':(.55,.9),'lateral_offset_ratio':(-.15,.15)},
 'insertion':{'grip_force_N':(3.,6.),'height_ratio':(.50,.90),'tilt_deg':(-15.,15.)},
}

# Explicit fixed-level validation only; the formal PROPERTY_BOUNDS stay unchanged.
FIXED_STIFFNESS_PROBE_LEVELS=(.4,.3,.2,.1,.05)

def validate_calibration_target(target,exploratory=False):
    if exploratory:
        if not math.isfinite(target) or target not in FIXED_STIFFNESS_PROBE_LEVELS:
            raise ValueError('Fixed stiffness probe permits only .40/.30/.20/.10/.05 N/mm')
    elif not math.isfinite(target) or not PROPERTY_BOUNDS[1,0]<=target<=PROPERTY_BOUNDS[1,1]:
        raise ValueError('Approved collection k_eff range is .3–1 N/mm')

def validate_fixed_stiffness_probe(task,properties,action,probe=None,descent_scale=1.):
    if probe is None:
        validate_calibration_target(properties['keff_N_mm'])
        return False
    if task!='insertion' or probe!={'mode':'fixed_keff_15cases_v1'}:
        raise ValueError('Fixed stiffness probe must be explicitly enabled for Insertion')
    validate_calibration_target(properties['keff_N_mm'],exploratory=True)
    if not math.isclose(properties['mass_kg'],.18,rel_tol=0,abs_tol=1e-12) or not math.isclose(properties['mu_table'],.9,rel_tol=0,abs_tol=1e-12):
        raise ValueError('Fixed stiffness probe requires 180g and table friction .9')
    keys=('grip_force_N','height_ratio','tilt_deg')
    if set(action)!=set(keys) or tuple(action[k] for k in keys) not in ((6.,.5,-15.),(4.5,.7,0.),(3.,.9,15.)):
        raise ValueError('Fixed stiffness probe requires one of the three requested actions')
    if descent_scale!=.6:raise ValueError('Fixed stiffness probe requires common descent scale .6')
    return True

def object_profile(name):
    p=PROFILES[name]
    return {**p,'dimensions_xyz_m':list(p['dimensions_xyz_m']),'name':name,
            'axes':'world x=fore-aft, y=closing width W, z=initial height H',
            'geometry_note':'rectangular bounding-box approximation; real doll mesh unavailable' if p['box_approximation'] else 'nominal rectangular specimen'}

def sample_properties(count,seed):
    """Uniform property coordinates only; NOT a Saltelli experiment dataset."""
    return np.random.default_rng(seed).uniform(PROPERTY_BOUNDS[:,0],PROPERTY_BOUNDS[:,1],(count,3))

def validate_action(task,action):
    bounds=ACTION_BOUNDS[task]
    if task == 'push' and action.get('speed_m_s') in (3., 5., 7.):
        # Explicit stress-pilot commands in this isolated copy.
        speed = action['speed_m_s']
        bounds = {**bounds, 'speed_m_s': (speed, speed)}
    if set(action)!=set(bounds):raise ValueError('Exactly the approved three research actions are required')
    for k,(low,high) in bounds.items():
        if not math.isfinite(action[k]) or not low<=action[k]<=high:raise ValueError(f'{k} outside [{low},{high}]')

INSERTION_DESCENT_SCALES=(1.,.8,.6,.4)
INSERTION_DESCENT_SCALE=.6

def validate_insertion_path_search(task,action,override=None):
    """Validate explicit validation-only search without changing research bounds."""
    if override is None:
        validate_action(task,action)
        return (INSERTION_DESCENT_SCALE if task=='insertion' else 1.),False
    if task!='insertion':raise ValueError('Insertion search override is only valid for insertion')
    if not isinstance(override,dict) or set(override)!={'mode','descent_scale'} or override['mode']!='height_descent_search':
        raise ValueError('Explicit height_descent_search mode and descent_scale required')
    scale=override['descent_scale']
    if isinstance(scale,bool) or not isinstance(scale,(int,float)) or scale not in INSERTION_DESCENT_SCALES:
        raise ValueError('Insertion descent scale must be one of 1, .8, .6, .4')
    bounds={**ACTION_BOUNDS['insertion'],'height_ratio':(.5,1.2)}
    if set(action)!=set(bounds):raise ValueError('Exactly the approved three research actions are required')
    for key,(low,high) in bounds.items():
        if not math.isfinite(action[key]) or not low<=action[key]<=high:raise ValueError(f'{key} outside [{low},{high}]')
    return float(scale),True

def insertion_descent_plan(origin_world_m,baseline_signed_descent_m,requested_scale=1.):
    """Scale the existing fixed-end nominal world-z descent; score stays 15 mm."""
    if isinstance(requested_scale,bool) or requested_scale not in INSERTION_DESCENT_SCALES:
        raise ValueError('Unsupported insertion descent scale')
    if not math.isfinite(baseline_signed_descent_m) or baseline_signed_descent_m>=0:
        raise ValueError('Insertion search requires a negative world-z nominal descent')
    origin=np.asarray(origin_world_m,dtype=float)
    if origin.shape!=(3,) or not np.isfinite(origin).all():raise ValueError('Finite xyz origin required')
    commanded=baseline_signed_descent_m*requested_scale
    return dict(baseline_signed_descent_m=float(baseline_signed_descent_m),requested_scale=float(requested_scale),
                commanded_signed_descent_m=float(commanded),origin_world_m=origin.tolist(),
                target_world_m=(origin+[0,0,commanded]).tolist(),evaluation_target_depth_m=.015)

def shape_score(compression):
    delta=max(0.,compression-.10)
    return min(1.,(1+math.exp(-.08/.03))/(1+math.exp(min(700.,(delta-.08)/.03))))

def lift_shape_score(compression):
    """Lift-only revision: remove the 10% allowance; preserve Insertion score."""
    delta=max(0.,compression)
    return min(1.,(1+math.exp(-.08/.03))/(1+math.exp(min(700.,(delta-.08)/.03))))

def lift_score(hold_fraction,max_compression):return float(np.clip(hold_fraction,0,1))*lift_shape_score(max_compression)
def push_score(error_m,fallen=False):
    return 0. if fallen else (1+math.exp(-5/2))/(1+math.exp(min(700.,(error_m*1000-5)/2)))
def insertion_score(depth_m,max_compression,fully_out=False):
    return 0. if fully_out else float(np.clip(depth_m/.015,0,1))*shape_score(max_compression)

def force_measure(normals,definition):
    if definition=='per_finger':return float(np.mean(normals))
    if definition=='sum':return float(np.sum(normals))
    raise ValueError('Force definition must explicitly be per_finger or sum')

def grip_target_reached(target,normals,relative_tolerance=.05):
    """Development controller settling check, not a research success criterion."""
    return min(normals)>0 and abs(force_measure(normals,'sum')-target)<=relative_tolerance*target

class NormalForceServo:
    """Contact-normal feedback -> bounded jaw-gap velocity -> existing position servos.

    This is simulated contact-force feedback, not actuator_force-as-normal-force
    and not a claim about a real PiPER driver. Gain units: m/(N s).
    """
    def __init__(self,target,definition,speed_limit=.01,gain=.004):
        force_measure([0.,0.],definition)
        self.target=target;self.definition=definition;self.speed_limit=speed_limit;self.gain=gain
    def update(self,gap,normals,dt):
        velocity=np.clip(self.gain*(force_measure(normals,self.definition)-self.target),-self.speed_limit,self.speed_limit)
        return float(np.clip(gap+dt*velocity,.001,.07))

class LiftHeightTracker:
    """Bounded upward reference correction from measured payload surface height.

    No change to grip action or gains. Contact loss must still stop the task.
    """
    def __init__(self,reference,speed_limit,acceleration):
        self.reference=float(reference);self.speed_limit=speed_limit;self.acceleration=acceleration;self.velocity=0.
    def update(self,height_deficit,dt):
        desired=float(np.clip(height_deficit/.1,0.,self.speed_limit))
        self.velocity+=float(np.clip(desired-self.velocity,-self.acceleration*dt,self.acceleration*dt))
        self.reference+=self.velocity*dt
        return self.reference

class ContactReleaseTracker:
    """Actual release starts a new observation interval after every recontact."""
    def __init__(self,duration):
        self.duration=duration;self.time=None;self.center=None;self.recontacts=0
    def observe(self,time,contact,center):
        if contact:
            if self.time is not None:self.recontacts+=1
            self.time=None;self.center=None
        elif self.time is None:
            self.time=float(time);self.center=np.asarray(center).copy()
        return self.time is not None and time-self.time>=self.duration-1e-12

def vertical_profile(distance,acceleration,speed_limit,dt):
    """Symmetric trapezoid (or triangle): acceleration is the research action.

    speed_limit is a common execution setting, not a fourth research action.
    """
    ta=min(speed_limit/acceleration,math.sqrt(distance/acceleration));vp=acceleration*ta
    cruise=max(0.,distance/vp-ta);duration=2*ta+cruise
    t=np.r_[np.arange(0,duration,dt),duration];z=np.empty_like(t);v=np.empty_like(t);a=np.empty_like(t)
    for i,x in enumerate(t):
        if x<ta:z[i]=.5*acceleration*x*x;v[i]=acceleration*x;a[i]=acceleration
        elif x<ta+cruise:z[i]=.5*acceleration*ta*ta+vp*(x-ta);v[i]=vp;a[i]=0.
        else:
            left=duration-x;z[i]=distance-.5*acceleration*left*left;v[i]=acceleration*left;a[i]=-acceleration
    z[0]=0.;z[-1]=distance;v[-1]=0.;a[-1]=0.
    return t,z,v,a
