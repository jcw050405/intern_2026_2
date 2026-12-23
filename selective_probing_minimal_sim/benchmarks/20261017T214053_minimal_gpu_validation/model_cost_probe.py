"""One-step feature and model replacement diagnostics, not research episodes."""
import argparse
import json
from pathlib import Path
import time
import xml.etree.ElementTree as ET

import mujoco
import mujoco_warp as mjw
import numpy as np
import warp as wp

HERE=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--label',default='model_switch_costs')
args=parser.parse_args()
OUT=HERE/args.label
OUT.mkdir(exist_ok=False)
wp.config.kernel_cache_dir=str(HERE/'warp_cache')
wp.init()
ref=np.load(HERE/'cpu313_reference/episode_000/replay.npz')
base=(HERE/'cpu313_reference/episode_000/minimal_scene/model/generated_piper_visual_demo.xml').read_text()
results=[]
for name,young,damping,mu in [('base',10000,.01,.5),('young50000',50000,.01,.5),
                              ('damping0p1',10000,.1,.5),('table0p9',10000,.01,.9),
                              ('base_again',10000,.01,.5)]:
    xml=ET.fromstring(base)
    elasticity=xml.find('.//flexcomp/elasticity')
    elasticity.set('young',str(young));elasticity.set('damping',str(damping))
    xml.find(".//geom[@name='research_table']").set('friction',f'{mu} .005 .0001')
    text=ET.tostring(xml,encoding='unicode')
    (OUT/f'{name}.xml').write_text(text)
    t=time.perf_counter();mjm=mujoco.MjModel.from_xml_string(text);compile_s=time.perf_counter()-t
    t=time.perf_counter();mjd=mujoco.MjData(mjm)
    # Same observed compressed pose for every case; velocity is a 10 ms finite difference.
    mjd.qpos[:]=ref['qpos'][179]
    mjd.qvel[:]=(ref['qpos'][179]-ref['qpos'][178])/.01
    mjd.ctrl[:]=ref['controls'][1799]
    mujoco.mj_forward(mjm,mjd);init_s=time.perf_counter()-t
    cpu=mujoco.MjData(mjm)
    cpu.qpos[:]=mjd.qpos;cpu.qvel[:]=mjd.qvel;cpu.ctrl[:]=mjd.ctrl
    mujoco.mj_step(mjm,cpu)
    table=mujoco.mj_name2id(mjm,mujoco.mjtObj.mjOBJ_GEOM,'research_table')
    fingers={mujoco.mj_name2id(mjm,mujoco.mjtObj.mjOBJ_GEOM,f'link{n}_collision_{i}') for n in [7,8] for i in [0,1]}
    with wp.ScopedDevice('cuda:0'):
        t=time.perf_counter();m=mjw.put_model(mjm);d=mjw.put_data(mjm,mjd,nworld=1,nconmax=512,njmax=2048)
        wp.synchronize();upload_s=time.perf_counter()-t
        t=time.perf_counter();mjw.step(m,d);wp.synchronize();step_s=time.perf_counter()-t
        mjw.get_data_into(mjd,mjm,d,0)
        table_mu=[];finger_mu=[]
        for c in mjd.contact:
            # get_data_into populates canonical geom[], not deprecated geom1/geom2.
            pair=set(map(int,c.geom))
            if -1 not in pair:continue
            if table in pair:table_mu.append(float(c.friction[0]))
            if pair & fingers:finger_mu.append(float(c.friction[0]))
        row={'case':name,'young_pa':young,'damping_s':damping,'mu_table':mu,
             'xml_compile_s':compile_s,'cpu_initialization_s':init_s,
             'put_model_and_data_s':upload_s,'first_step_cached_s':step_s,
             'stiffness_cpu_gpu_max_abs_error':float(np.max(np.abs(m.flex_stiffness.numpy()-mjm.flex_stiffness))),
             'gpu_spring_norm':float(np.linalg.norm(mjd.qfrc_spring)),
             'cpu_spring_norm':float(np.linalg.norm(cpu.qfrc_spring)),
             'gpu_damper_norm':float(np.linalg.norm(mjd.qfrc_damper)),
             'cpu_damper_norm':float(np.linalg.norm(cpu.qfrc_damper)),
             'gpu_actuator_force':mjd.actuator_force.tolist(),'cpu_actuator_force':cpu.actuator_force.tolist(),
             'gpu_table_contact_mu':sorted(set(table_mu)), 'gpu_finger_contact_mu':sorted(set(finger_mu)),
             'overflow':d.overflow.numpy().tolist()}
    results.append(row);print(json.dumps(row),flush=True)
(OUT/'report.json').write_text(json.dumps({'status':'completed','note':'One step from a compressed snapshot with finite-difference velocity; parameter variants are engineering diagnostics, not approved research priors.','cases':results},indent=2))
