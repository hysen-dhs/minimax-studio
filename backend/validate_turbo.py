import json,asyncio,sys,os
from pathlib import Path
r=Path('F:/AIGC')
os.chdir(r/'ComfyUI')
sys.path.insert(0,str(Path.cwd()))
import folder_paths, nodes,execution
from utils.extra_config import load_extra_path_config
load_extra_path_config('extra_model_paths.yaml')
folder_paths.set_input_directory(str(r/'input'))
async def test():
    await nodes.init_extra_nodes(init_custom_nodes=False)
    for g in json.loads((r/'Studio/temp/turbo-tests.json').read_text()):
        result=await execution.validate_prompt('check',g,None)
        print('VALID',result[0],str(result[1])[:200],str(result[3])[:800])
asyncio.run(test())
