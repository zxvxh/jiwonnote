"""Run from original repository root after copying the supplied files there."""
from pathlib import Path
import shutil
CSS='''<style>.agent-panel{border:1px solid #dbe5fa;background:#f8faff;border-radius:14px;padding:14px;margin:14px 0;overflow-wrap:anywhere}.agent-top,.agent-actions{display:flex;align-items:center;flex-wrap:wrap;gap:12px}.agent-top strong{color:#2458c6}.agent-top small{flex:1}.agent-panel button{border:1px solid #cbd9f1;background:white;white-space:normal}.agent-panel button:disabled{opacity:.5;cursor:default}.agent-settings{display:grid;gap:12px;margin-top:12px}.agent-settings input,.agent-settings textarea{width:100%;min-width:0;padding:10px;border:1px solid #cbd9f1;border-radius:8px}.agent-highlight{color:#2458c6!important;font-weight:700}@media(max-width:480px){.agent-actions{align-items:stretch;flex-direction:column}.agent-actions button{width:100%}}</style>'''
def replace(s,old,new):
    if s.count(old)!=1: raise RuntimeError(f'Expected exactly one anchor: {old[:100]} (found {s.count(old)})')
    return s.replace(old,new,1)

def patch(s):
    if 'window.makeAgentPanel(T.default)' in s:return s
    s=replace(s,'<script src="./api-config.js"></script>','<script src="./api-config.js"></script>'+CSS+'<script src="./agent-client.js?v=1"></script>')
    s=replace(s,'function g2(){','const AgentPanel=window.makeAgentPanel(T.default);\nfunction g2(){')
    anchor='u&&space==="personal"&&hUI(WorkspaceBackup,{key:space,state:l,save:M,space})),n&&'
    s=replace(s,anchor,'u&&space==="personal"&&hUI(WorkspaceBackup,{key:space,state:l,save:M,space})),u&&space==="personal"&&hUI(AgentPanel,{space,save:M}),n&&')
    anchor='T.default.createElement("b",null,N.title),nextAction(N)'
    s=replace(s,anchor,'T.default.createElement("b",null,N.title),N.agentUpdatedAt&&hUI("small",{className:"agent-highlight"},"메일 업데이트"+(N.agentResult?" · "+N.agentResult:"")),nextAction(N)')
    return s
if __name__=='__main__':
    targets=[p for p in [Path('index.html'),Path('preview/index.html')] if p.is_file()]
    if not targets:raise SystemExit('Run in the existing repository root.')
    # Validate both versions before writing either.
    result={p:patch(p.read_text(encoding='utf-8')) for p in targets}
    for p,s in result.items():p.write_text(s,encoding='utf-8')
    if Path('preview').is_dir():
        for name in ['agent-client.js','api-config.js']:shutil.copyfile(name,Path('preview')/name)
    print('Patched:',*[str(p) for p in result])
