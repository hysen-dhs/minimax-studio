"""Export Studio graphs without opening the production jobs database."""
import ast,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
source=ast.parse((root/'backend/app.py').read_text(encoding='utf8'))
scope={'model':json.loads((root/'workflows/base.json').read_text(encoding='utf-8-sig'))['nodes'][0]['widgets_values_named']}
for node in source.body:
    if isinstance(node,ast.FunctionDef) and node.name in ('image_graph','canvas') or isinstance(node,ast.Assign) and getattr(node.targets[0],'id','')=='IMAGE_SIZES':
        exec(compile(ast.Module(body=[node],type_ignores=[]),'app.py','exec'),scope)
cases=[]
for mode in ['文生图','图片编辑']:
    for res in ['2K','1K','4K']:
        for ratio in ['1:1','16:9','9:16']:
            c=dict(mode=mode,res=res,ratio=ratio,prompt='山谷中的湖泊，晨雾与松林' if mode=='文生图' else '将天空改成日落时的暖色调',first='sample.png',seed=42)
            g=scope['image_graph'](c,'H3-Image')
            cases.append(g)
            if res=='2K' and ratio=='1:1':
                (root.parent/'workflows'/('H3-Image-INT8-'+mode+'.api.json')).write_text(json.dumps(g,ensure_ascii=False,indent=2),encoding='utf8')
for mode in ['文生图','图片编辑']:
    for w,h in [(1920,1080),(1080,1920),(3840,2160),(6272,2688)]:
        c.update(mode=mode,res='自定义',width=w,height=h)
        cases.append(scope['image_graph'](c,'H3-Image'))
(root/'temp/image-tests.json').write_text(json.dumps(cases))
