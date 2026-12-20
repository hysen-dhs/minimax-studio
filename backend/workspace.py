"""Per-job scratch space under ComfyUI input/output. Only marked trees are owned."""
import logging
import os
import re
import stat
import time
import psutil

log = logging.getLogger('uvicorn.error')
MARK = '.studio-task'
NAME = re.compile(r'[0-9]{14}-[0-9]+(?:-[0-9]+)?')


def plain(path):
    return not (path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT) if os.name == 'nt' else not path.is_symlink()


def checked_root(base):
    root = base / 'StudioTemp'
    if root.resolve() != root or (root.exists() and not plain(root)):
        raise OSError(f'Unsafe StudioTemp path: {root}')
    return root


def create(inputs, outputs, job):
    roots = [checked_root(base) for base in (inputs, outputs)]
    for root in roots:
        root.mkdir(exist_ok=True)
    stem = time.strftime('%Y%m%d%H%M%S') + '-' + str(job['cfg']['seed'])
    name = stem
    index = 1
    while any(os.path.lexists(root/name) for root in roots):
        index += 1
        name = f'{stem}-{index}'
    folders = [root/name for root in roots]
    for folder in folders:
        folder.mkdir()
        (folder/MARK).write_text(job['id'], encoding='ascii')
    (folders[1]/'raw').mkdir()
    return folders


def clear_contents(folder, top=False):
    for entry in folder.iterdir():
        if top and entry.name == MARK:
            continue
        if not plain(entry) or entry.name in ('project.json', 'project.db'):
            raise OSError(f'Skipping protected path: {entry}')
        if entry.is_dir():
            clear_contents(entry)
            entry.rmdir()
        else:
            entry.unlink()


def cleanup(*bases):
    for proc in psutil.process_iter(['name']):
        try:
            if 'ffmpeg' in (proc.info['name'] or '').lower() and any(
                'studiotemp' in arg.lower() for arg in proc.cmdline()
            ):
                log.warning('FFmpeg is still using StudioTemp, cleanup deferred')
                return
        except psutil.NoSuchProcess:
            continue
        except psutil.AccessDenied:
            log.warning('Cannot verify FFmpeg state, cleanup deferred')
            return
    for base in bases:
        try:
            root = checked_root(base)
            if not root.exists():
                continue
            entries = list(root.iterdir())
        except OSError:
            log.warning('Cannot inspect StudioTemp in %s', base, exc_info=True)
            continue
        for folder in entries:
            try:
                if not NAME.fullmatch(folder.name) or not plain(folder) or not folder.is_dir():
                    continue
                marker = folder/MARK
                if not marker.is_file() or not plain(marker) or marker.stat().st_size != 32:
                    continue
                if not re.fullmatch(rb'[a-f0-9]{32}', marker.read_bytes()):
                    continue
                clear_contents(folder, True)
                marker.unlink()
                folder.rmdir()
            except OSError:
                log.warning('Retaining busy or unsafe task path %s', folder, exc_info=True)
