"""Additive fixed-fixture scene; original robot, flex and table settings preserved."""
from pathlib import Path
import xml.etree.ElementTree as ET
from build_piper_scene import build_scene,vec,load_config
import math

FIXTURE_NAMES=('insertion_wall_left','insertion_wall_right','insertion_floor')


def build_insertion_scene(robot,scene_config,fixture,output):
    output=build_scene(robot,scene_config,output)
    tree=ET.parse(output);root=tree.getroot();world=root.find('worldbody')
    x,y,z=fixture['mouth_world_m'];gap=fixture['gap_m'];length=fixture['length_m'];th=fixture['wall_thickness_m'];depth=fixture['cavity_depth_m']
    if 'width_ratio' in fixture:
        expected=fixture['width_ratio']*load_config(scene_config)['block_depth_m']
        if not math.isclose(gap,expected,rel_tol=1e-12,abs_tol=1e-12):raise ValueError('Slot width/config mismatch')
    common={'type':'box','friction':vec(fixture['friction']),'solref':vec(fixture['solref']),'solimp':vec(fixture['solimp']),'priority':'1','rgba':'.7 .5 .3 1'}
    for sign,name in [(-1,FIXTURE_NAMES[0]),(1,FIXTURE_NAMES[1])]:
        ET.SubElement(world,'geom',name=name,pos=vec([x,y+sign*(gap+th)/2,z-depth/2]),size=vec([length/2,th/2,depth/2]),**common)
    ET.SubElement(world,'geom',name=FIXTURE_NAMES[2],pos=vec([x,y,z-depth-th/2]),size=vec([length/2,(gap+2*th)/2,th/2]),**common)
    tree.write(output,encoding='unicode',xml_declaration=True)
    return Path(output)
