import subprocess,sys,os,time,webbrowser,urllib.request,socket
from pathlib import Path
import psutil
import workspace
root=Path(__file__).resolve().parents[1]
os.chdir(root)
os.environ.update(NO_PROXY='127.0.0.1,localhost',TEMP=str(root/'temp'),TMP=str(root/'temp'))
base='http://127.0.0.1:8888'
def alive(url):
    try:
        with urllib.request.urlopen(url,timeout=2) as r:return r.status==200
    except Exception:return False
pid=root/'temp/studio.pid'
def studio_processes():
    for proc in psutil.process_iter(['name','cmdline']):
        try:
            if 'backend.app:api' in (proc.info['cmdline'] or []) and Path(proc.cwd())==root:
                yield proc
        except (psutil.NoSuchProcess,psutil.AccessDenied):pass
if 'stop' in sys.argv:
    active=list(studio_processes())
    if active:pid.write_text(str(max(active,key=lambda p:p.create_time()).pid))

    if pid.exists():
        try:
            p=psutil.Process(int(pid.read_text()))
            if 'backend.app:api' in p.cmdline() and Path(p.cwd())==root:
                import json
                state=json.load(urllib.request.urlopen(base+'/api/state',timeout=4))
                if state.get('pe_busy') or state.get('queue') or any(j['state'] in ('运行中','排队中') for j in state['jobs']):
                    sys.exit('Cancel Studio tasks first.')
                try:
                    queue=json.load(urllib.request.urlopen('http://127.0.0.1:8188/queue',timeout=4))
                except (OSError,ValueError):
                    queue=None
                    print('ComfyUI unavailable. Deferring temporary file cleanup.')
                if queue is not None and (queue['queue_running'] or queue['queue_pending']):
                    sys.exit('Wait for ComfyUI tasks first.')
                request=urllib.request.Request(base+'/api/prepare-stop',data=b'',headers={'X-Studio':'1'})
                if json.load(urllib.request.urlopen(request,timeout=4)) != p.pid:
                    sys.exit('Studio PID mismatch.')
                p.terminate()
                p.wait(timeout=8)
                # Windows terminate bypasses the ASGI shutdown event.
                if queue is not None:
                    workspace.cleanup(root.parent/'input',root.parent/'output')
        except psutil.NoSuchProcess:pass
        pid.unlink()
    sys.exit()
def spawn(args,name):
    with open(root/'logs'/(name+'.log'),'a',encoding='utf8') as f:
        return subprocess.Popen(args,stdout=f,stderr=f,creationflags=subprocess.CREATE_NO_WINDOW)
if not alive('http://127.0.0.1:8188/system_stats'):
    engine=spawn([str(root/'backend/engine.cmd')],'engine')
    for _ in range(120):
        if alive('http://127.0.0.1:8188/system_stats'):break
        if engine.poll() is not None:sys.exit('ComfyUI failed. See Studio/logs/engine.log')
        time.sleep(.5)
    else:sys.exit('ComfyUI startup timeout. See Studio/logs/engine.log')
if not alive(base+'/api/state'):
    with socket.socket() as sock:
        if sock.connect_ex(('127.0.0.1',8888))==0:sys.exit('Port 8888 busy')
    p=spawn([sys.executable,'-m','uvicorn','backend.app:api','--host','127.0.0.1','--port','8888','--no-access-log'],'studio')
    for _ in range(60):
        if alive(base+'/api/state'):break
        if p.poll()!=None:sys.exit('See logs/studio.log')
        time.sleep(.5)
    else:sys.exit('Startup timeout')
    pid.write_text(str(max(studio_processes(),key=lambda p:p.create_time()).pid))
if 'check' not in sys.argv:webbrowser.open(base)
