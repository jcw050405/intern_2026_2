"""Contact overlays for native replay. Rendering consumes recorded or cached data."""
from collections import defaultdict
import csv
import gzip
import json
import math

import mujoco as mj
import numpy as np

from contact_telemetry import CONTACT_DTYPE, FORCE_EPS, ContactGroups, contact_snapshot, force_on_side

PALETTE = {
    'EE / object': (1., .86, .08), 'Object / table': (.37, .80, 1.),
    'Robot / table': (1., .51, .70), 'Robot / environment': (.78, .48, 1.),
    'Object self': (.35, .91, .70), 'Robot / object': (.98, .65, .12),
    'Object / environment': (.58, .61, 1.), 'Robot self': (.80, .72, .65), 'Object / object': (.69, .89, .55), 'Other': (.76, .76, .76),
}
CATEGORY_KEYS = {ord(str(i)): categories for i, categories in enumerate(
    [('EE / object','Robot / object'), ('Object / table',), ('Robot / table',),
     ('Robot / environment','Object / environment'), ('Object self',), ('Robot self','Object / object','Other')],1)}
SCALE = .006
NORMAL_LENGTH = .012
CAP = .12
REACTION = (1., .17, .13, .97)
ACTION = (.18, .47, 1., .97)
SUPPORT = (.68, .84, .93, .94)
NORMAL = (.34, .92, .32, .96)
FRICTION = (1., .53, .10, .97)
NORMAL_FORCE = (.51, 1., .19, .97)


def open_legacy(path):
    zipped = path/'contacts.jsonl.gz'
    plain = path/'contacts.jsonl'
    if zipped.is_file():
        return gzip.open(zipped,'rt')
    return plain.open() if plain.is_file() else None


def legacy_frames(path, frame_times):
    frames = defaultdict(dict)
    timestamps = np.rint(frame_times*1e8).astype(np.int64)
    stream = open_legacy(path)
    if stream is None:
        return {}
    metrics = path/'metrics.csv'
    # One recorded force snapshot belongs to the archive state time indicated by
    # its metric row (older archives use state_time - dt for the force).
    index = {}
    if metrics.is_file():
        with metrics.open(newline='') as f:
            for row in csv.DictReader(f):
                if not row.get('time_force_s') or not row.get('time_state_s'):
                    continue
                key = round(float(row['time_force_s'])*1e8)
                state = round(float(row['time_state_s'])*1e8)
                index[key] = int(np.searchsorted(timestamps,state))
    with stream:
        for line in stream:
            row = json.loads(line)
            if row.get('time_force_s') is None or 'position_world_m' not in row:
                continue
            stamp = round(row['time_force_s']*1e8)
            i = index.get(stamp)
            if i is None or i >= len(timestamps):
                continue
            point = tuple(row['position_world_m'])
            identifier = (row.get('geom_id'),row.get('geom'),row.get('element'),row.get('vertex'),point)
            frames[i][identifier] = row
    return {i:list(records.values()) for i,records in frames.items()}


class ReplayContacts:
    def __init__(self, model, path, frames):
        self.model = model
        self.times = frames['time_s']
        self.frames = frames
        self.command_z = np.full(len(self.times),np.nan)
        metrics = path/'metrics.csv'
        if metrics.is_file():
            with metrics.open(newline='') as f:
                rows = list(csv.DictReader(f))
            if len(rows) == len(self.times):
                self.command_z[:] = [float(row['command_wrist_z_m']) if row.get('command_wrist_z_m') else np.nan
                                     for row in rows]
        self.group = ContactGroups(model)
        self.categories = set(PALETTE)
        self.vectors = set('FNLT')
        self.draw = self.show_panel = True
        self.show_candidates = False
        self.aggregate = False
        self.opposite = True
        self.changed = True
        self.last = None
        self.first = None
        self.dense = None
        self.panels = []
        self.panel_times = np.empty(0)
        self.geom_cache = {}
        self.scratch = mj.MjData(model)
        self.geom_ids = {name:i for i,name in enumerate(self.group.names)}
        out = path/'contact_steps.npz'
        if out.is_file():
            with np.load(out,allow_pickle=False) as z:
                self.dense = {k:z[k] for k in ('time_s','state_end_s','contacts','offsets')}
        detail = path/'contact_panel.json'
        if detail.is_file():
            self.panels = json.loads(detail.read_text())
            self.panel_times = np.array([r['time_s'] for r in self.panels])
        history = path/'events.jsonl'
        if history.is_file():
            for line in history.read_text().splitlines():
                event = json.loads(line)
                if event['type']=='first_contact':
                    self.first = event['time_s']
                    break
        self.legacy = legacy_frames(path,self.times)
        if self.dense is None and self.legacy:
            self.aggregate = True
        if self.first is None:
            for i, records in self.legacy.items():
                if any(row.get('body_name') in ('link6','link7','link8') and
                       row.get('local_force_N') and row['local_force_N'][0] > FORCE_EPS for row in records):
                    self.first = records[0]['time_force_s']
                    self.first_label = 'first sampled'
                    break
        self.first_label = getattr(self,'first_label','first contact')
        # Legacy position queries are done once before the render loop; the
        # viewer consumes cached pairs rather than solving on the render path.
        if self.dense is None:
            for i,qpos in enumerate(frames['qpos']):
                self.geometry(qpos,frames['qvel'][i],i,skip_flex=i in self.legacy)
        self.ids = {'joint5':mj.mj_name2id(model,mj.mjtObj.mjOBJ_JOINT,'joint5'),
                    'wrist':mj.mj_name2id(model,mj.mjtObj.mjOBJ_BODY,'link6'),
                    'servo5':mj.mj_name2id(model,mj.mjtObj.mjOBJ_ACTUATOR,'joint5')}

    def key(self, key):
        if key in CATEGORY_KEYS:
            for name in CATEGORY_KEYS[key]:
                self.categories.symmetric_difference_update({name})
        elif chr(key) in 'FNLT':
            self.vectors.symmetric_difference_update({chr(key)})
        elif chr(key) in 'CDAGB':
            attr = dict(C='draw',D='show_panel',A='aggregate',G='show_candidates',B='opposite')[chr(key)]
            setattr(self,attr,not getattr(self,attr))
        else:
            return
        self.changed = True

    def recorded(self,i):
        old = self.legacy.get(i,[])
        rows = np.zeros(len(old),dtype=CONTACT_DTYPE)
        for j, r in enumerate(old):
            side = int(r['flex_side'])
            geom = r.get('geom_id')
            if geom is None:
                geom = self.geom_ids.get(r.get('geom'),-1)
            rows[j]['geom'] = [-1,-1]
            rows[j]['geom'][1-side] = geom
            rows[j]['flex'] = [-1,-1]
            rows[j]['flex'][side] = 0
            if geom < 0 and self.model.nflex == 1:
                # Legacy flex–flex is only determinate in a single-flex scene.
                rows[j]['flex'][1-side] = 0
            rows[j]['elem'] = [-1,-1]
            rows[j]['elem'][side] = r.get('element',-1)
            rows[j]['vert'] = [-1,-1]
            rows[j]['vert'][side] = r.get('vertex',-1)
            rows[j]['distance'] = r.get('dist_m',np.nan)
            rows[j]['position'] = r['position_world_m']
            frame = r.get('frame_rows_world')
            rows[j]['frame'] = np.asarray(frame) if frame is not None else np.nan
            if r.get('local_force_N') is not None:
                rows[j]['wrench'][:3] = r['local_force_N']
                rows[j]['wrench'][3:] = r.get('local_torque_Nm',[np.nan]*3)
            else:
                rows[j]['wrench'] = np.nan
        return rows,old[0]['time_force_s'] if old else None

    def geometry(self,qpos,qvel,i,*,skip_flex=False):
        cache_key = (i,skip_flex)
        if cache_key not in self.geom_cache:
            self.scratch.qpos[:] = qpos
            self.scratch.qvel[:] = qvel
            # Position pipeline yields geometric contacts, without a force solve.
            mj.mj_fwdPosition(self.model,self.scratch)
            c = contact_snapshot(self.model,self.scratch,solved=False)
            if skip_flex:
                c = c[(c['flex'] < 0).all(axis=1)]
            self.geom_cache[cache_key] = c
        return self.geom_cache[cache_key]

    def samples(self,data,i):
        t = float(self.times[i])
        if self.dense is not None:
            solved = self.dense
            j = int(np.searchsorted(solved['time_s'],t-1e-9))
            if j<len(solved['time_s']) and abs(t-solved['time_s'][j])<1e-8:
                rows = solved['contacts'][solved['offsets'][j]:solved['offsets'][j+1]]
                return rows,np.empty(0,dtype=CONTACT_DTYPE),t,'Recorded solve'
            if abs(t-solved['state_end_s'][-1])<1e-8:
                return np.empty(0,dtype=CONTACT_DTYPE),self.geometry(data.qpos,data.qvel,i),None,'Final pose geometry · force N/A'
        known, force_time = self.recorded(i)
        geometry = self.geometry(data.qpos,data.qvel,i,skip_flex=bool(len(known)))
        return known,geometry,force_time,'Recorded Flex subset' if len(known) else 'Pose geometry · force N/A'

    @staticmethod
    def marker(scene,p,color,radius):
        if scene.ngeom >= scene.maxgeom:
            return
        g = scene.geoms[scene.ngeom]
        mj.mjv_initGeom(g,mj.mjtGeom.mjGEOM_SPHERE,np.full(3,radius),p,np.eye(3).ravel(),np.asarray(color))
        scene.ngeom += 1

    @staticmethod
    def arrow(scene,p,v,color,*,scale=SCALE,width=.00065):
        length = np.linalg.norm(v)*scale
        if not np.isfinite(length) or length < 1e-6 or scene.ngeom >= scene.maxgeom:
            return
        g = scene.geoms[scene.ngeom]
        mj.mjv_initGeom(g,mj.mjtGeom.mjGEOM_ARROW,np.zeros(3),np.zeros(3),np.eye(3).ravel(),np.asarray(color))
        mj.mjv_connector(g,mj.mjtGeom.mjGEOM_ARROW,width,p,p+v*(scale*min(1.,CAP/length)))
        scene.ngeom += 1

    def arrows(self, scene, p, f, n, fn, ft, receiver, *, opposite):
        if 'F' in self.vectors:
            self.arrow(scene,p,f,REACTION if receiver else SUPPORT)
            if receiver and opposite:
                self.arrow(scene,p,-f,ACTION)
        if 'N' in self.vectors:
            self.arrow(scene,p,n,NORMAL,scale=NORMAL_LENGTH,width=.00045)
        if 'L' in self.vectors:
            self.arrow(scene,p,fn,NORMAL_FORCE)
        if 'T' in self.vectors:
            self.arrow(scene,p,ft,FRICTION)

    def overlay(self,v,data,i,phase):
        if self.last == i and not self.changed:
            return self.text
        self.last, self.changed = i, False
        scene = v.user_scn
        scene.ngeom = 0
        if not self.draw and not self.show_panel:
            self.text = None
            return None
        known, geom, stamp, source = self.samples(data,i)
        counts = defaultdict(int)
        active_count = 0
        candidate_count = 0
        active_details = []
        total = np.zeros((3,3))
        net_groups = defaultdict(list)
        for rows, geometry in ((known,False),(geom,True)):
            wrench = rows['wrench']
            valid = np.isfinite(wrench[:,:3]).all(axis=1)
            active_mask = valid & (np.linalg.norm(np.nan_to_num(wrench),axis=1) > FORCE_EPS)
            for row, active in zip(rows,active_mask):
                category, robot_side = self.group.identify(row)
                active_count += int(active)
                candidate_count += int(not active)
                if active:
                    counts[category] += 1
                    active_details.append((category,self.group.pair(row),row['position']))
                if robot_side is not None and active:
                    f,_,_,fn,ft = force_on_side(row,robot_side)
                    total += [f,fn,ft]
                if not self.draw or category not in self.categories or (not active and not geometry and not self.show_candidates):
                    continue
                if not active and not self.show_candidates and not (geometry and row['distance']<=0):
                    continue
                p = row['position']
                color = (*PALETTE[category],1. if active else .42)
                self.marker(scene,p,color,.0015 if active else .00105)
                receiver = robot_side is not None
                side = robot_side if receiver else (self.group.sides(row).index('object') if 'object' in self.group.sides(row) else 1)
                if active:
                    f,_,n,fn,ft = force_on_side(row,side)
                    if self.aggregate:
                        net_groups[(category,receiver)].append((p,f,n,fn,ft,robot_side is not None and 'object' in self.group.sides(row)))
                    else:
                        self.arrows(scene,p,f,n,fn,ft,receiver,opposite=self.opposite and 'object' in self.group.sides(row))
                elif 'N' in self.vectors:
                    n = row['frame'][0] * (2*side-1)
                    self.arrow(scene,p,n,(*NORMAL[:3],.38),scale=NORMAL_LENGTH,width=.0004)
        for (category,receiver), vectors in net_groups.items():
            p,f,n,fn,ft = (np.array(values) for values in zip(*(x[:5] for x in vectors)))
            weight = np.maximum(np.linalg.norm(f,axis=1),FORCE_EPS)
            anchor = np.average(p,axis=0,weights=weight)
            net_n = np.sum(n*weight[:,None],axis=0)
            net_n /= max(np.linalg.norm(net_n),FORCE_EPS)
            self.arrows(scene,anchor,f.sum(axis=0),net_n,fn.sum(axis=0),ft.sum(axis=0),receiver,
                        opposite=self.opposite and any(x[5] for x in vectors))
        if not self.show_panel:
            self.text = None
            return None
        fmt=lambda val,dec=2: 'N/A' if val is None or not np.isfinite(val) else f'{val:.{dec}f}'
        if self.first is not None:
            elapsed = fmt(float(data.time)-self.first,4)+' s'
        else:
            elapsed = 'N/A'
        is_rec = source=='Recorded solve'
        is_subset = source=='Recorded Flex subset'
        j = int(np.searchsorted(self.panel_times,float(data.time)-1e-9))
        panel = self.panels[j] if j<len(self.panels) and abs(self.panel_times[j]-float(data.time))<1e-8 else {}
        selected = next((x for x in active_details if x[0] in ('EE / object','Robot / object','Robot / table')),
                        active_details[0] if active_details else None)
        if selected is None and len(geom):
            row = next((r for r in geom if r['distance']<=0),None)
            if row is not None:
                selected=('',self.group.pair(row),row['position'])
        names = ', '.join(f'{k} {n}' for k,n in counts.items()) or ('No active contact' if is_rec else 'Active N/A')
        contact = selected[1] if selected is not None else 'N/A'
        pos = ' / '.join(f'{p*1000:.1f}' for p in selected[2]) if selected is not None else 'N/A'
        robot_observed = is_rec or is_subset and any(self.group.identify(row)[1] is not None for row in known)
        pactual = panel.get('ee_pitch_deg')
        if pactual is None and self.ids['wrist']>=0:
            pactual = float(np.degrees(np.arcsin(np.clip(data.xmat[self.ids['wrist'],8],-1,1))))
        j5_error = panel.get('j5_error_deg')
        z_error = panel.get('z_error_mm')
        servo = panel.get('qfrc_actuator_5')
        jid, aid = self.ids['joint5'], self.ids['servo5']
        if jid >= 0 and aid >= 0:
            if j5_error is None:
                j5_error = float(np.degrees(data.qpos[self.model.jnt_qposadr[jid]]-data.ctrl[aid]))
            if (servo is None and 'actuator_output' in self.frames and 'applied_force_valid' in self.frames
                    and self.frames['applied_force_valid'][i]):
                servo = float(self.frames['actuator_output'][i,aid]*self.model.actuator_gear[aid,0])
        if z_error is None and self.ids['wrist'] >= 0 and np.isfinite(self.command_z[i]):
            z_error = float((data.xpos[self.ids['wrist'],2]-self.command_z[i])*1000)
        fx,fy,fz = total[0] if robot_observed else [None]*3
        norm = float(np.linalg.norm(total[0])) if robot_observed else None
        elevation = math.degrees(math.atan2(fz,math.hypot(fx,fy))) if norm is not None and norm>FORCE_EPS else None
        norm_t = lambda data: fmt(float(np.linalg.norm(data))) if robot_observed else 'N/A'
        labels = ('CONTACT DYNAMICS\nStep / since '+self.first_label+'\nSource / force time (s)\nActive / candidates or geometry'
                  '\nCategories\nRepresentative pair / XYZ (mm)\nRobot Fx / Fy / Fz (N)\n|F| / |normal| / |friction| (N)'
                  '\nForce elevation (deg)\nEE pitch target / actual (deg)\nObject / pad / relative (deg)'
                  '\nJ5 contact / servo (N m)\nJ5 error (deg) / EE Z error (mm)\nScale / keys')
        values = '\n'.join([
            'Aggregate' if self.aggregate else 'Per contact', phase+' / '+elapsed, source+' / '+fmt(stamp,4),
            (str(active_count) if is_rec or is_subset else 'N/A')+' / '+str(candidate_count),
            names,contact+' / '+pos,' / '.join(map(fmt,(fx,fy,fz))),
            ' / '.join((fmt(norm),norm_t(total[1]),norm_t(total[2]))),fmt(elevation),
            fmt(panel.get('target_pitch_deg'))+' / '+fmt(pactual),
            ' / '.join(fmt(panel.get(k)) for k in ('object_pitch_deg','ee_surface_pitch_deg','relative_angle_deg')),
            ' / '.join((fmt(panel.get('tau5_robot_Nm'),3),fmt(servo,3))),
            ' / '.join((fmt(j5_error),fmt(z_error))),
            '6 mm/N, cap 120 mm | C D A G B, 1-6, F N L T, [ ]',
        ])
        self.text = (None,mj.mjtGridPos.mjGRID_BOTTOMLEFT,labels,values)
        return self.text
