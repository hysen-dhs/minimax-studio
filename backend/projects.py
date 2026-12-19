"""Project index, isolated history and managed media directories."""
import json
import os
import re
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path

from fastapi import HTTPException

MEDIA = {'.png': '图片', '.mp4': '视频', '.wav': '音频'}
ACTIVE = ('排队中', '运行中')


def snapshot(conn, path):
    folder = path.parent / 'backups'
    folder.mkdir(exist_ok=True)
    target = folder / f'{path.name}.{time.time_ns()}.sqlite'
    tmp = target.with_suffix('.partial')
    try:
        with closing(sqlite3.connect(tmp)) as copy:
            conn.backup(copy)
            if copy.execute('pragma integrity_check').fetchone() != ('ok',):
                raise HTTPException(409, '数据库备份校验失败')
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)
    for old in sorted(folder.glob(path.name + '.*.sqlite'))[:-3]:
        old.unlink()


def title(value):
    if not isinstance(value, str):
        raise HTTPException(400, '项目名称无效')
    value = value.strip()
    if (not 1 <= len(value) <= 64 or value.endswith('.') or
            re.search(r'[<>:"/\\|?*\x00-\x1f]', value) or Path(value).is_reserved()):
        raise HTTPException(400, '请输入有效项目名，最多 64 个字符')
    return value


def local_path(value):
    path = Path(value.strip())
    if not path.is_absolute() or not re.fullmatch('[A-Za-z]:', path.drive):
        raise HTTPException(400, '请输入本地磁盘的完整目录路径')
    return path.resolve()


def safe(root, *parts):
    path = root.joinpath(*parts)
    if path.resolve() != path or not path.is_relative_to(root):
        raise HTTPException(409, '项目路径异常，请检查目录链接')
    return path


def metadata(root):
    info = json.loads(safe(root, 'project.json').read_text(encoding='utf8'))
    if not isinstance(info, dict) or not isinstance(info.get('id'),str) or info.get('format') != 1 or not re.fullmatch(
            '[a-f0-9]{32}', str(info.get('id', ''))):
        raise HTTPException(400, '项目格式无效')
    title(info['name'])
    return info


class Projects:
    def __init__(self, db, default, jobs, validate):
        self.validate = validate
        self.db, self.default, self.jobs = db, default, jobs
        self.loaded = set()
        self.entries = {}
        self.indexed = bool(db.execute(
            "select 1 from sqlite_master where type='table' and name='projects'"
        ).fetchone())
        if self.indexed:
            for key, name, path, recent in db.execute(
                    'select id,name,path,recent from projects order by touched'):
                self.entries[key] = dict(id=key, name=name, path=path, recent=recent)

    def register(self, info, root, recent=True):
        if not self.indexed:
            filename = self.db.execute('pragma database_list').fetchone()[2]
            if filename:
                snapshot(self.db, Path(filename))
            self.db.execute('create table projects(id text primary key,name text,path text,recent integer,touched integer)')
            self.indexed = True
        key, name = info['id'], info['name']
        self.db.execute('insert or replace into projects values(?,?,?,?,?)',
                        (key, name, str(root), recent, time.time_ns()))
        self.entries.pop(key, None)
        self.entries[key] = dict(id=key, name=name, path=str(root), recent=recent)
        return self.entries[key]

    def root(self, key):
        if key not in self.entries:
            raise HTTPException(404, '未登记此项目')
        root = Path(self.entries[key]['path'])
        try:
            if metadata(root)['id'] == key and safe(root, 'project.db').is_file():
                return root
        except (OSError, ValueError, KeyError):
            pass
        raise HTTPException(409, '项目目录不可用，请检查磁盘或重新打开项目')

    def folder(self, key, suffix, output=False, create=False):
        path = safe(self.root(key), '生成结果' if output else '参考素材', MEDIA[suffix])
        if create:
            path.mkdir(exist_ok=True, parents=True)
        return path

    def connect(self, key):
        return sqlite3.connect((self.root(key) / 'project.db').as_uri() + '?mode=rw',
                               uri=True, isolation_level=None)

    def create(self, name, parent):
        name = title(name)
        root = (local_path(parent) if parent.strip() else self.default) / name
        if root.exists():
            raise HTTPException(409, '目录已存在，请更换名称或打开已有项目')
        root.mkdir(parents=True)
        key = uuid.uuid4().hex
        info = dict(id=key, name=name, format=1)
        with closing(sqlite3.connect(root / 'project.db')) as conn:
            conn.execute('create table jobs(id text primary key,data text)')
            conn.execute('create table identity(id text primary key)')
            conn.execute('insert into identity values(?)', (key,))
            conn.commit()
        (root / 'project.json').write_text(json.dumps(info, ensure_ascii=False), encoding='utf8')
        return self.register(info, root)

    def open(self, path):
        root = local_path(path)
        if root.name == 'project.json':
            root = root.parent
        info = metadata(root)
        key = info['id']
        if key in self.entries and Path(self.entries[key]['path']) != root:
            if Path(self.entries[key]['path']).exists() or any(
                    j.get('project') == key and j['state'] in ACTIVE for j in self.jobs.values()):
                raise HTTPException(409, '项目标识重复或任务仍在执行')
        file = safe(root, 'project.db')
        with closing(sqlite3.connect(file.as_uri() + '?mode=ro', uri=True)) as conn:
            if conn.execute('select id from identity').fetchone() != (key,):
                raise HTTPException(409, '项目数据库与描述文件不匹配')
            conn.execute('select id,data from jobs limit 0')
        rows = self.read_history(key, root)
        result = self.register(info, root)
        self.install_history(key, rows)
        return result

    def load(self, key):
        if not key or key in self.loaded:
            return
        self.install_history(key, self.read_history(key, self.root(key)))

    def read_history(self, key, root):
        rows = {}
        uri = safe(root, 'project.db').as_uri() + '?mode=ro'
        with closing(sqlite3.connect(uri, uri=True)) as conn:
            for ident, data in conn.execute('select id,data from jobs order by rowid'):
                j = json.loads(data)
                if (not re.fullmatch('[a-f0-9]{32}', ident) or j['id'] != ident
                        or j.get('project') != key or j['state'] in ACTIVE
                        or self.jobs.get(ident, j).get('project') != key):
                    raise HTTPException(409, '项目历史记录异常')
                if j['state'] not in ('已完成','已取消','失败','已中断'):
                    raise HTTPException(409,'无法识别的任务状态')
                cfg = self.validate(j['cfg']).model_dump()
                j['cfg'] = cfg
                names = [cfg.get('first'),cfg.get('last'),*cfg.get('images',[]),
                         *cfg.get('videos',[]),*cfg.get('audios',[])]
                if any(n and not re.fullmatch(r'[a-f0-9]{32}\.(png|mp4|wav)', n) for n in names):
                    raise HTTPException(409,'无效素材记录')
                for field in ('ordinal','total','created'):
                    if not isinstance(j.get(field), (int,float)):
                        raise HTTPException(409,'任务数据异常')
                rows[ident] = j
        return rows

    def install_history(self, key, rows):
        for ident, j in list(self.jobs.items()):
            if j.get('project') == key and j['state'] not in ACTIVE and not j.get('pending_sync'):
                self.jobs.pop(ident)
        for ident,j in rows.items():
            self.jobs.setdefault(ident,j)
        self.loaded.add(key)

    def manage(self, op, key, name):
        if op == 'hide' and key in self.entries:
            return self.register(self.entries[key], Path(self.entries[key]['path']), False)
        root = self.root(key)
        info = metadata(root)
        if op == 'rename':
            info['name'] = title(name)
            temp = root / (uuid.uuid4().hex + '.tmp')
            temp.write_text(json.dumps(info, ensure_ascii=False), encoding='utf8')
            temp.replace(root / 'project.json')
        elif op == 'folder':
            os.startfile(root)
        elif op != 'select':
            raise HTTPException(400, '无效项目操作')
        self.load(key)
        return self.register(info, root)
