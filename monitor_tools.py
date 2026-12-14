"""Read-only local process and disk health snapshot."""
import os, shutil, time

def health_snapshot():
    data={"uptime_seconds":int(time.monotonic()),"disk_free_bytes":shutil.disk_usage(".").free,
          "process_id":os.getpid()}
    try:
        import psutil
        proc=psutil.Process()
        data.update({"cpu_percent":psutil.cpu_percent(interval=0.2),
                     "memory_rss_bytes":proc.memory_info().rss,
                     "memory_percent":proc.memory_percent(),
                     "threads":proc.num_threads()})
    except ImportError:
        data["note"]="psutil غير مثبت؛ بيانات CPU/RAM غير متاحة."
    return data
