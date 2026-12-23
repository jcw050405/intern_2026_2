"""Compute local surfaces and contact wrench from the original solved intervals."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys

import mujoco as mj
import numpy as np

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[1]
sys.path.append(str(ROOT / 'minimal_scene'))
from contact_telemetry import ContactGroups, FORCE_EPS, force_on_side


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True).clip(1e-15)


def pitch(v):
    return float(np.degrees(np.arctan2(v[2], np.hypot(*v[:2]))))


def angle(a, b):
    return float(np.degrees(np.arctan2(np.linalg.norm(np.cross(a, b)), np.dot(a, b))))


def surface_angles(a, b):
    # Flip the object/EE outward normal into the same hemisphere before comparing.
    b = b if a @ b >= 0 else -b
    yaw = lambda n: np.degrees(np.arctan2(n[1], n[0]))
    return pitch(a), pitch(b), pitch(a)-pitch(b), float((yaw(a)-yaw(b)+180)%360-180), angle(a,b)


class Boundary:
    def __init__(self, model):
        tets = model.flex_elem.reshape(-1, 4)
        faces = {}
        for i, tet in enumerate(tets):
            for j, opp in enumerate(tet):
                key = tuple(sorted(np.delete(tet,j)))
                faces.setdefault(key, []).append((i, int(opp)))
        unique = [(face,*owner[0]) for face, owner in faces.items() if len(owner) == 1]
        self.faces = np.array([row[0] for row in unique])
        self.owner = np.array([row[1] for row in unique])
        self.opp = np.array([row[2] for row in unique])
        self.all = np.arange(len(unique))
        self.by_tet = {j: np.flatnonzero(self.owner==j) for j in np.unique(self.owner)}
        self.by_vertex = {j: np.flatnonzero(np.any(self.faces==j,axis=1)) for j in np.unique(self.faces)}

    def geometry(self, vertices):
        tri = vertices[self.faces]
        normal = unit(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]))
        inward = np.einsum('ij,ij->i',normal,vertices[self.opp]-tri[:,0]) > 0
        normal[inward] *= -1
        return tri, normal

    def closest(self, point, tri, normal, element=-1, vertex=-1, subset=None):
        if subset is not None:
            ids, mode = subset, 'expected_front'
        elif vertex in self.by_vertex:
            ids, mode = self.by_vertex[vertex], 'vertex_boundary'
        elif element in self.by_tet:
            ids, mode = self.by_tet[element], 'element_boundary'
        else:
            ids, mode = self.all, 'nearest_boundary'
        b = tri[ids]
        n = normal[ids]
        # Project onto triangle when inside, otherwise onto closest edge.
        start = b
        edge = np.roll(b,-1,axis=1)-b
        rel = point-start
        ticks = np.clip(np.einsum('ijk,ijk->ij',rel,edge) / np.sum(edge*edge,axis=2).clip(1e-20),0,1)
        edge_d2 = np.min(np.sum((rel-edge*ticks[...,None])**2,axis=2),axis=1)
        dot = np.einsum('ij,ij->i',n,point-b[:,0])
        projected = point-dot[:,None]*n
        checks = np.einsum('ijk,ik->ij',np.cross(edge,projected[:,None]-start),n)
        inside = np.all(checks>=-1e-12,axis=1) | np.all(checks<=1e-12,axis=1)
        distance = np.where(inside,dot**2,edge_d2)
        i = int(np.argmin(distance))
        return int(ids[i]), mode, float(np.sqrt(distance[i]))


def box_face(model, d, gid, point, outward_solver=None):
    if model.geom_type[gid] != mj.mjtGeom.mjGEOM_BOX:
        return None
    R = d.geom_xmat[gid].reshape(3,3)
    p = R.T @ (point-d.geom_xpos[gid])
    half = model.geom_size[gid]
    closest = np.tile(np.clip(p,-half,half),(6,1))
    axes = np.repeat(np.arange(3),2)
    signs = np.tile([-1,1],3)
    closest[np.arange(6),axes] = signs*half[axes]
    distances = np.linalg.norm(closest-p,axis=1)
    normals = R[:,axes].T * signs[:,None]
    choices = np.flatnonzero(distances <= distances.min()+.00025)
    i = int(choices[np.argmax(normals[choices]@outward_solver)]) if outward_solver is not None else int(choices[0])
    label = f"{'xyz'[axes[i]]}{'+' if signs[i]>0 else '-'}"
    return normals[i], label, len(choices), float(distances[i])


def table_normal(model, d):
    return d.geom_xmat[model.geom('research_table').id].reshape(3,3)[:,2]


def put_vec(row, prefix, values):
    row.update({f'{prefix}_{k}': float(x) for k,x in zip('xyz', values)})


def save_csv(path, rows):
    fields = list(dict.fromkeys(k for item in rows for k in item))
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def analyze(episode):
    model = mj.MjModel.from_xml_path(str(episode/'scene.xml'))
    data, target = mj.MjData(model), mj.MjData(model)
    group = ContactGroups(model)
    mesh = Boundary(model)
    wrist, joint5 = model.body('link6').id, model.joint('joint5').id
    arm_qpos = [model.joint(f'joint{i}').qposadr[0] for i in range(1,7)]
    id5 = int(model.jnt_dofadr[joint5])
    dt = model.opt.timestep
    jp, jr = np.zeros((3,model.nv)), np.zeros((3,model.nv))
    stages = [json.loads(line) for line in (episode/'events.jsonl').read_text().splitlines()]
    event = lambda key: next((e['time_s'] for e in stages if e['type']==key), None)
    enter = lambda phase: next((e['time_s'] for e in stages if e['type']=='phase_enter' and e['phase']==phase), None)
    t0 = event('first_contact')
    target_R = np.asarray(json.loads((episode/'push_horizontal_reference.json').read_text())['wrist_R_world'])
    summary = json.loads((episode/'summary.json').read_text())
    pads = [model.geom(f'link{i}_collision_0').id for i in [7,8]]
    points, states = [], []
    render_rows = []
    with np.load(episode/'contact_steps.npz',allow_pickle=False) as z:
        raw = {k:z[k] for k in z.files}
    sampled = raw['time_s']
    assert np.max(abs(raw['state_end_s']-sampled-dt)) < 5e-12
    timing_error = 0.
    for i, time in enumerate(sampled):
        if time < t0-.25-1e-9:
            continue
        data.qpos[:]=raw['qpos'][i]
        mj.mj_kinematics(model,data); mj.mj_comPos(model,data); mj.mj_flex(model,data)
        vertices=raw['vertices'][i]
        timing_error = max(timing_error, float(np.max(np.abs(data.flexvert_xpos-vertices))))
        assert timing_error < 1e-12, timing_error
        R = data.xmat[wrist].reshape(3,3)
        ntable = table_normal(model,data)
        forward = R[:,2]
        axis, origin = data.xaxis[joint5], data.xanchor[joint5]
        pitch_gain = float(np.cross(axis,forward)@ntable / np.sqrt(1-(forward@ntable)**2))
        q, ref = data.qpos[arm_qpos], raw['ctrl'][i,:6]
        row = dict(time_s=float(time), t_s=float(time-t0), step=int(raw['step'][i]), phase=str(raw['phase'][i]),
                   ee_pitch_deg=pitch(forward), target_pitch_deg=pitch(target_R[:,2]),
                   z_error_mm=float((data.xpos[wrist,2]-raw['target_pos'][i,2])*1000),
                   qvel5_rad_s=float(raw['qvel'][i,id5]), pitch_derivative_j5=pitch_gain)
        put_vec(row,'ee_m',data.xpos[wrist])
        put_vec(row,'target_m',raw['target_pos'][i])
        put_vec(row,'joint5_axis',axis)
        put_vec(row,'joint5_center_m',origin)
        for j in range(6):
            row.update({f'j{j+1}_target_rad':float(ref[j]), f'j{j+1}_actual_rad':float(q[j]),
                        f'j{j+1}_error_deg':float(np.degrees(q[j]-ref[j]))})
        for field in ('qacc','qfrc_actuator','qfrc_bias','qfrc_gravcomp','qfrc_passive','qfrc_constraint','qfrc_smooth'):
            row[field+'_5'] = float(raw[field][i,4])
        tri, mesh_normals = mesh.geometry(vertices)
        contacts = raw['contacts'][raw['offsets'][i]:raw['offsets'][i+1]]
        row['active_total'] = row['active_robot'] = row['active_ee_object'] = row['candidates'] = 0
        forces = {k:np.zeros(3) for k in ('robot_N','ee_object_N','ee_object_normal_N','ee_object_tangent_N','robot_normal_N','robot_tangent_N')}
        tau5 = Counter()
        normal_weight = []
        geom_angles = []
        object_normals = []
        contact_positions = []
        robot_geom_set = set()
        for k, c in enumerate(contacts):
            category, robot_side = group.identify(c)
            active = bool(c['address']>=0 and np.linalg.norm(c['wrench'])>FORCE_EPS)
            row['active_total'] += int(active)
            row['candidates'] += int(not active)
            if robot_side is None or not active:
                continue
            row['active_robot'] += 1
            robot_geom_set.add(group.pair(c))
            position = c['position']
            force, torque, solver_inward, force_n, force_t = force_on_side(c,robot_side)
            arm = position-origin
            moment = float(axis @ (np.cross(arm,force)+torque))
            body_id = int(model.geom_bodyid[c['geom'][robot_side]])
            # Upstream links do not receive generalized force around joint5.
            ancestor = body_id
            joint5_body = int(model.jnt_bodyid[joint5])
            while ancestor and ancestor != joint5_body:
                ancestor = int(model.body_parentid[ancestor])
            if ancestor == 0:
                moment = 0.
            forces['robot_N'] += force
            forces['robot_normal_N'] += force_n
            forces['robot_tangent_N'] += force_t
            tau5['robot'] += moment
            if category != 'EE / object':
                continue
            row['active_ee_object'] += 1
            forces['ee_object_N'] += force
            forces['ee_object_normal_N'] += force_n
            forces['ee_object_tangent_N'] += force_t
            tau5['ee_object'] += moment
            tau5['horizontal'] += float(axis@np.cross(arm,[force[0],force[1],0.]))
            tau5['vertical'] += float(axis@np.cross(arm,[0.,0.,force[2]]))
            tau5['direct'] += float(axis@torque)
            mj.mj_jac(model,data,jp,jr,position,body_id)
            jac_moment = float(jp[:,id5]@force+jr[:,id5]@torque)
            tau5['jacobian'] += jac_moment
            side = 1-robot_side
            g = int(c['geom'][robot_side])
            idx, mapping, surface_dist = mesh.closest(position,tri,mesh_normals,int(c['elem'][side]),int(c['vert'][side]))
            n_obj = mesh_normals[idx]
            record = dict(t_s=row['t_s'],time_s=float(time),step=row['step'],phase=row['phase'],contact_id=k,
                          robot_geom=group.names[g], element=int(c['elem'][side]), vertex=int(c['vert'][side]),
                          boundary_vertex_ids=' '.join(map(str,mesh.faces[idx])), boundary_selection=mapping,
                          distance_to_triangle_mm=1000*surface_dist, penetration_mm=-1000*float(c['distance']),
                          solver_vs_mesh_deg=angle(n_obj,solver_inward),
                          normal_force_N=float(c['wrench'][0]), tangent_force_N=float(np.linalg.norm(force_t)),
                          tau5_Nm=moment,jacobian_tau5_Nm=jac_moment)
            for prefix,vec in [('contact_m',position),('force_N',force),('normal_force_N',force_n),
                               ('tangent_N',force_t),('direct_torque_Nm',torque),('object_outward',n_obj),
                               ('solver_on_robot',solver_inward)]:
                put_vec(record,prefix,vec)
            for l,v in enumerate(tri[idx]):
                put_vec(record,f'v{l+1}_m',v)
            face = box_face(model,data,g,position,-solver_inward)
            if face is not None:
                n_ee, label, candidates, face_dist = face
                po,pe,delta,yaw,d3 = surface_angles(n_obj,-n_ee)
                record.update(object_pitch_deg=po,ee_surface_pitch_deg=pe,pitch_difference_deg=delta,
                              yaw_difference_deg=yaw,relative_angle_deg=d3,
                              ee_face=label,ee_face_candidates=candidates,ee_face_distance_mm=1000*face_dist,
                              pad_region='distal' if group.names[g].endswith('_0') else 'proximal')
                put_vec(record,'ee_outward',n_ee)
                geom_angles.append([po,pe,delta,yaw,d3,record['solver_vs_mesh_deg']])
                object_normals.append(n_obj)
                normal_weight.append(max(0,c['wrench'][0]))
            contact_positions.append(position)
            points.append(record)
        if geom_angles:
            weights = np.asarray(normal_weight)
            values = np.asarray(geom_angles)
            means = np.average(values,axis=0,weights=weights)
            keys = ('object_pitch_deg','ee_surface_pitch_deg','pitch_difference_deg','yaw_difference_deg',
                    'relative_angle_deg','solver_vs_mesh_deg')
            row.update(dict(zip(keys,map(float,means))))
            nv = np.asarray(object_normals)
            avg = unit(nv.mean(axis=0))
            wavg = unit(np.average(nv,axis=0,weights=weights))
            put_vec(row,'object_normal_mean',avg)
            put_vec(row,'object_normal_weighted',wavg)
            row['object_normal_spread_deg'] = float(max(angle(v,wavg) for v in nv))
            row['local_pitch_range_deg'] = float(np.ptp(values[:,0]))
            put_vec(row,'contact_centroid_m',np.mean(contact_positions,axis=0))
        if time < t0 and row['active_ee_object']==0:
            # Estimate the front patch nearest the world +X face centre of each distal pad.
            front = np.flatnonzero(mesh_normals[:,0] < -.25)
            if len(front):
                predicted = []
                for g in pads:
                    rot = data.geom_xmat[g].reshape(3,3)
                    j = int(np.argmax(np.abs(rot[0])))
                    n = rot[:,j]*np.sign(rot[0,j])
                    pad_face = data.geom_xpos[g]+model.geom_size[g,j]*n
                    index, _, dist = mesh.closest(pad_face,tri,mesh_normals,subset=front)
                    predicted.append((dist,index,n))
                dist,index,n = min(predicted,key=lambda item:item[0])
                row['expected_gap_mm'] = 1000*dist
                row['expected_face_vertices'] = ' '.join(map(str,mesh.faces[index]))
                put_vec(row,'expected_face_center_m',tri[index].mean(axis=0))
                put_vec(row,'expected_object_normal',mesh_normals[index])
                put_vec(row,'expected_ee_outward',n)
                pa,pb,dp,dy,d3 = surface_angles(mesh_normals[index],-n)
                row.update(expected_object_pitch_deg=pa,expected_ee_surface_pitch_deg=pb,
                           expected_pitch_difference_deg=dp,expected_yaw_difference_deg=dy,
                           expected_relative_angle_deg=d3)
        for k,v in forces.items():
            put_vec(row,k,v)
            row[k+'_norm'] = float(np.linalg.norm(v))
        row['force_elevation_deg'] = pitch(forces['robot_N']) if row['active_robot'] else None
        row['N_sum_ee_object'] = float(sum(normal_weight))
        for name in ('robot','ee_object','horizontal','vertical','direct','jacobian'):
            row['tau5_'+name+'_Nm'] = tau5[name]
        row['contact_pairs'] = ', '.join(sorted(robot_geom_set))
        states.append(row)
    statsdir = RUN/'analysis'
    save_csv(statsdir/f'{episode.name}_steps.csv',states)
    save_csv(statsdir/f'{episode.name}_contacts.csv',points)
    # A compact panel sidecar is aligned to solve time, independently of replay cadence.
    panel_keys=('time_s','t_s','phase','active_total','active_robot','active_ee_object','candidates','contact_pairs',
                'robot_N_x','robot_N_y','robot_N_z','robot_N_norm','robot_normal_N_norm','robot_tangent_N_norm',
                'force_elevation_deg','ee_pitch_deg','target_pitch_deg','object_pitch_deg','ee_surface_pitch_deg',
                'relative_angle_deg','tau5_robot_Nm','qfrc_actuator_5','j5_error_deg','z_error_mm')
    panel = [{k:row[k] for k in panel_keys if row.get(k) is not None} for row in states]
    (episode/'contact_panel.json').write_text(json.dumps(panel,allow_nan=False))
    result = dict(case=episode.name,J=summary['J'],status=summary['status'],
                  first_contact_s=t0, push_start_s=enter('push'), push_end_s=enter('release') or summary['simulated_seconds'],
                  retreat_s=enter('release'), first_environment_contact_s=event('robot_table_contact'),
                  before_start_s=states[0]['time_s'], last_s=states[-1]['time_s'],
                  mesh_timing_max_error_m=timing_error, step_count=len(states), contact_points=len(points))
    return result


def main():
    (RUN/'analysis').mkdir(exist_ok=True)
    episodes = sorted((RUN/'episodes').glob('*/contact_steps.npz'))
    result = [analyze(p.parent) for p in episodes]
    (RUN/'analysis/events.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    for row in result:
        print(row,flush=True)


if __name__ == '__main__':
    main()
