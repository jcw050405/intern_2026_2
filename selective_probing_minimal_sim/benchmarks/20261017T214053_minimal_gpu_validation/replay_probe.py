"""Small same-control CPU/Warp physics probe, never changes source models."""
import argparse
import json
from pathlib import Path
import resource
import time
import traceback

import mujoco
import numpy as np

HERE = Path(__file__).resolve().parent
REFERENCE = HERE / 'cpu313_reference/episode_000'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--backend', choices=['cpu', 'gpu'], required=True)
    p.add_argument('--device', default='cuda:0')
    p.add_argument('--batch', type=int, default=1)
    p.add_argument('--label', required=True)
    p.add_argument('--parity', action='store_true')
    p.add_argument('--barrier', default=None)
    args = p.parse_args()
    out = HERE / args.label
    out.mkdir(exist_ok=False)
    timings = {'start_unix': time.time()}
    report = {'args': vars(args), 'mujoco': mujoco.__version__, 'timings': timings,
              'status': 'started', 'trace_origin': str(REFERENCE)}
    try:
        ref = np.load(REFERENCE/'replay.npz')
        controls = ref['controls']
        t = time.perf_counter()
        model = mujoco.MjModel.from_xml_path(str(REFERENCE/'minimal_scene/model/generated_piper_visual_demo.xml'))
        timings['xml_compile_s'] = time.perf_counter()-t
        t = time.perf_counter()
        data = mujoco.MjData(model)
        data.qpos[:] = ref['initial_qpos']
        data.qvel[:] = ref['initial_qvel']
        data.act[:] = ref['initial_act']
        data.ctrl[:] = controls[0]
        mujoco.mj_forward(model, data)
        timings['cpu_initialization_s'] = time.perf_counter()-t
        report['model'] = {'nv': model.nv, 'nflex': model.nflex, 'nflexvert': model.nflexvert,
                           'nflexelem': model.nflexelem, 'dt': model.opt.timestep,
                           'integrator': int(model.opt.integrator), 'solver': int(model.opt.solver),
                           'damping': model.flex_damping.tolist(), 'nsteps': len(controls)}
        qpos, vertices, distances, counts = [], [], [], []
        if args.backend == 'cpu':
            t = time.perf_counter()
            for i, ctrl in enumerate(controls):
                data.ctrl[:] = ctrl
                mujoco.mj_step(model, data)
                if (i+1) % 10 == 0:
                    qpos.append(data.qpos.copy())
                    vertices.append(data.flexvert_xpos.copy())
                    distances.append(min([c.dist for c in data.contact], default=float('nan')))
                    counts.append(data.ncon)
            timings['physics_with_observation_s'] = time.perf_counter()-t
            report['warnings'] = data.warning.number.tolist()
        else:
            import warp as wp
            import mujoco_warp as mjw
            from gpu_kernels import set_control, increment
            wp.config.kernel_cache_dir = str(HERE/'warp_cache')
            t = time.perf_counter()
            wp.init()
            timings['warp_init_s'] = time.perf_counter()-t
            device = wp.get_device(args.device)
            if not device.is_cuda:
                raise RuntimeError('GPU probe requires CUDA, CPU fallback forbidden')
            report['device'] = {'alias': device.alias, 'name': device.name, 'arch': device.arch,
                                'is_cuda': device.is_cuda}
            report['warp'] = wp.__version__
            with wp.ScopedDevice(device):
                t = time.perf_counter()
                m = mjw.put_model(model)
                d = mjw.put_data(model, data, nworld=args.batch, nconmax=512, njmax=2048)
                wp.synchronize_device(device)
                timings['put_model_and_data_s'] = time.perf_counter()-t
                report['model_fields'] = {n: list(getattr(m,n).shape) for n in
                                          ['flex_stiffness','flex_damping','body_mass','geom_friction']}
                t = time.perf_counter()
                wp.timing_begin(wp.TIMING_KERNEL)
                mjw.step(m,d)
                wp.synchronize_device(device)
                timings['first_step_compile_s'] = time.perf_counter()-t
                events = wp.timing_end()
                (out/'cuda_first_step_events.json').write_text(json.dumps([
                    {'name': e.name, 'device': str(e.device), 'ms': e.elapsed} for e in events], indent=2))
                report['cuda_first_step_event_count'] = len(events)
                # A fresh initial Data ensures compilation does not advance measured trajectories.
                t = time.perf_counter()
                d = mjw.put_data(model, data, nworld=args.batch, nconmax=512, njmax=2048)
                c = wp.array(controls.astype(np.float32), dtype=float)
                counter = wp.zeros(1, dtype=int)
                wp.synchronize_device(device)
                timings['reset_and_controls_s'] = time.perf_counter()-t
                # Compile control kernels outside capture.
                wp.launch(set_control, dim=(args.batch,model.nu), inputs=[c,counter,d.ctrl])
                wp.launch(increment, dim=1, inputs=[counter])
                counter.zero_()
                wp.synchronize_device(device)
                t = time.perf_counter()
                with wp.ScopedCapture(device=device) as capture:
                    for _ in range(10):
                        wp.launch(set_control, dim=(args.batch,model.nu), inputs=[c,counter,d.ctrl])
                        mjw.step(m,d)
                        wp.launch(increment, dim=1, inputs=[counter])
                timings['graph_capture_s'] = time.perf_counter()-t
                report['graph_nodes_chunk_steps'] = 10
                if args.barrier:
                    (out/'READY').write_text('ready\n')
                    deadline = time.monotonic()+180
                    while not Path(args.barrier).exists():
                        if time.monotonic()>deadline:
                            raise TimeoutError('dual-GPU start barrier timeout')
                        time.sleep(.01)
                timings['physics_start_unix'] = time.time()
                t = time.perf_counter()
                for _ in range(len(controls)//10):
                    wp.capture_launch(capture.graph)
                    if args.parity:
                        qpos.append(d.qpos.numpy()[0].copy())
                        vertices.append(d.flexvert_xpos.numpy()[0].copy())
                        # get_data_into preserves contact diagnostics with flex identifiers.
                        mjw.get_data_into(data, model, d, 0)
                        distances.append(min([x.dist for x in data.contact], default=float('nan')))
                        counts.append(data.ncon)
                wp.synchronize_device(device)
                elapsed = time.perf_counter()-t
                timings['physics_end_unix'] = time.time()
                timings['physics_with_observation_s' if args.parity else 'physics_s'] = elapsed
                report['overflow'] = d.overflow.numpy().tolist()
                report['final_qpos_all'] = d.qpos.numpy().tolist()
                if not args.parity:
                    qpos.append(d.qpos.numpy()[0].copy())
                    vertices.append(d.flexvert_xpos.numpy()[0].copy())
                    mjw.get_data_into(data,model,d,0)
                    distances.append(min([x.dist for x in data.contact],default=float('nan')))
                    counts.append(data.ncon)
                # CUDA event reports actual graph replay on the selected GPU, without a renderer.
                report['physics_device'] = str(d.qpos.device)
                report['physics_only_steps_per_s'] = len(controls)*args.batch/elapsed
        elapsed = timings.get('physics_s', timings.get('physics_with_observation_s'))
        report['aggregate_steps'] = len(controls)*args.batch
        report['steps_per_s'] = report['aggregate_steps']/elapsed
        report['episodes_per_s'] = args.batch/elapsed
        report['sim_time_per_wall'] = len(controls)*model.opt.timestep*args.batch/elapsed
        t = time.perf_counter()
        np.savez(out/'trace.npz',qpos=np.array(qpos),vertices=np.array(vertices),
                 min_dist=np.array(distances),ncon=np.array(counts))
        timings['save_npz_s'] = time.perf_counter()-t
        report['status'] = 'completed'
    except Exception as e:
        report.update(status='failed',error=repr(e),traceback=traceback.format_exc())
        print(report['traceback'],flush=True)
    report['maxrss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    timings['end_unix'] = time.time()
    (out/'report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k not in ['final_qpos_all','traceback']}),flush=True)
    return 0 if report['status']=='completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
