
"""把 model/model.py 编译成 CDM，写到工作目录的 rebuilt.cdm。"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'model'))
import engine

work = Path(sys.argv[1])
out = work / 'rebuilt.cdm'
spec = engine.load_model_module(HERE / 'model' / 'model.py')
raise SystemExit(engine.build(spec, HERE / 'model', out=str(out), report=False))
