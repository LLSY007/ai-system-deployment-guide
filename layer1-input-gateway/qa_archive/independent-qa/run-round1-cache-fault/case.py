from pathlib import Path
import sys,json
from unittest.mock import patch
from fde_gateway import AgentSystemOrchestrator,SmartRuleBasedProvider
from fde_gateway.runtime.storage import ProjectStore
p=Path(sys.argv[1]); w=p/'work'
def engine():
 return AgentSystemOrchestrator('meeting',SmartRuleBasedProvider(model_family='one'),SmartRuleBasedProvider(model_family='two'),w)
e=engine();e.run_mode_a('编制会务简报，面向内部评审团队用于提交会务报告。')
orig=ProjectStore._atomic_write; failed=[]
def transient_export_only(path,value):
 if Path(path).name=='project_spec_v1.1.json' and not failed:
  failed.append(str(Path(path).name));raise OSError('synthetic ordinary cache write error')
 return orig(path,value)
ret={}
with patch.object(ProjectStore,'_atomic_write',staticmethod(transient_export_only)):
 try: ret['returned']=e.run_mode_b('把导出格式改成 CSV').status
 except Exception as x: ret['raised']=type(x).__name__
ret['injected']=failed
ret['current_version']=e.ssot_controller.ssot.version
fresh=engine();ret['restored_version']=fresh.ssot_controller.ssot.version
ret['old_retained']=fresh.store.load_version('meeting','v1.0').version=='v1.0'
ret['history']=fresh.store.list_versions('meeting')
print(json.dumps(ret,ensure_ascii=False));(p/'observed.json').write_text(json.dumps(ret,ensure_ascii=False,indent=2))
