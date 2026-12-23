"""Wait for passive MuJoCo GL ownership threads before interpreter shutdown."""
import threading

def finish_passive_viewer(handle,threads_before):
    handle.close()
    for thread in threading.enumerate():
        if thread not in threads_before and '_launch_internal' in thread.name:
            thread.join(timeout=5.)
            if thread.is_alive():raise RuntimeError('MuJoCo rendering thread did not finish after close')
