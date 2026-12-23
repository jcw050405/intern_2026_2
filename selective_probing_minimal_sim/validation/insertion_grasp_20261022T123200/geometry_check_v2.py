from pathlib import Path
import json,sys,copy
import numpy as np,mujoco
P=Path(__file__).resolve().parent;R=P.parents[1];sys.path.insert(0,str(R/'minimal_scene'))
from build_piper_scene import DEFAULT_ROBOT,load_config
from insertion_scene import build_insertion_scene
from grasp_insertion_geometry import nominal_path,collision_gate
material=load_config(R/'minimal_scene/config/push_scene_development.json');material['timestep_s']=.0005;(P/'scene_config.json').write_text(json.dumps(material,indent=2))
base=json.loads((R/'minimal_scene/config/grasp_insertion_development.json').read_text());results={}
for label,length,h,tilt in [('full_walls',.08,.95,0),('short_upright',.028,.95,0),('short_tilt',.028,.95,5),('short_lower',.028,.85,5)]:
 c=copy.deepcopy(base);c['fixture']['length_m']=length;c['grasp_height_ratio_H0']=h;c['insertion_tilt_deg']=tilt
 p=P/'geometry_v2'/label;p.mkdir(parents=True)
 scene=build_insertion_scene(DEFAULT_ROBOT,P/'scene_config.json',c['fixture'],p/'scene.xml');m=mujoco.MjModel.from_xml_path(str(scene));d=mujoco.MjData(m);mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'development_open'));mujoco.mj_fwdPosition(m,d)
 try:path=nominal_path(m,d,c);out=collision_gate(m,d,path);(p/'path.json').write_text(json.dumps(path))
 except Exception as e:out={'pass':False,'error':repr(e)}
 (p/'config.json').write_text(json.dumps(c,indent=2));(p/'geometry.json').write_text(json.dumps(out,indent=2));results[label]=out
(P/'geometry_summary_v2.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
