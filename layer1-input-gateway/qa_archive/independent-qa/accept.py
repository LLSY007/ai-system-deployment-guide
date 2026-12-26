"""Execute from a clean local venv with the frozen wheel installed; synthetic meetings only."""
import concurrent.futures as cf
import importlib.metadata
import json, os, pathlib, platform, socket, statistics, subprocess, sys, tempfile, time, traceback
from contextlib import contextmanager
from unittest.mock import patch
P=pathlib.Path
RUN=P(sys.argv[1]).resolve()
assert RUN.is_dir()
WORK=RUN/'business'; WORK.mkdir()
OUT=RUN/'acceptance.json'
from fde_gateway import AgentSystemOrchestrator, SmartRuleBasedProvider
from fde_gateway.core.guardrails import StateOrderViolationError, run_a2_fidelity_diff_gate
from fde_gateway.runtime.storage import ProjectStore
import fde_gateway
assert P(sys.prefix).resolve() in P(fde_gateway.__file__).resolve().parents, fde_gateway.__file__
result=dict(platform=platform.platform(),python=sys.version,version=importlib.metadata.version('fde-layer1-gateway'), tests={})
def save():
    OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2))
def check(name,func):
    start=time.perf_counter()
    try: details=func(); report=dict(status='PASS', details=details)
    except Exception as e: report=dict(status='FAIL',detail=type(e).__name__+': '+str(e),trace=traceback.format_exc(limit=6))
    report['sec']=round(time.perf_counter()-start,3)
    result['tests'][name]=report; save()
    print(name,report['status'],report['sec'],flush=True)
def cli(*args,expect=0,timeout=12, fmt=True):
    p=subprocess.run([sys.executable,'-I','-m','fde_gateway',*map(str,args)],capture_output=True,text=True,cwd=WORK,timeout=timeout)
    if p.returncode not in (expect if isinstance(expect,tuple) else (expect,)):
        raise AssertionError((args,p.returncode,(p.stderr or p.stdout)[-500:]))
    return json.loads(p.stdout) if fmt else p.stdout.strip()
def argv(pid): return ['--project-id',pid,'--workspace',WORK]
def engine(pid):
    return AgentSystemOrchestrator(project_id=pid, primary_provider=SmartRuleBasedProvider(model_name='normal-fixture',model_family='offline-a'), blind_tester_provider=SmartRuleBasedProvider(model_name='review-fixture',model_family='offline-b'),workspace_dir=WORK)
START='编制会务简报，面向内部评审团队用于提交会务报告。'
UPDATE='把导出格式改成 CSV'
def locked(eng):
    r=eng.run_mode_a(START)
    assert r.ssot and r.ssot.version=='v1.0' and r.status=='LOCKED_READY_FOR_DISPATCH', r.status
    return r
def stable(obj): return json.dumps(obj.to_dict(),sort_keys=True,ensure_ascii=False)
def dist(ms):
    a=sorted(ms)
    return {f'p{q}_ms':round(a[(len(a)*q+99)//100-1],1) for q in (50,95,99)}
def pulse(n,workers):
    """Separate OS processes sharing the same synthetic project; bounded max unfinished jobs."""
    pid=f'meeting_{n}'
    def submit(i):
        t=time.perf_counter(); cli('sandbox-check',*argv(pid),'--message',f'会务记录第{i:03d}条，请先讨论。')
        return (time.perf_counter()-t)*1000
    with cf.ThreadPoolExecutor(max_workers=workers) as pool:
        results=list(pool.map(submit,range(n)))
    st=cli('status',*argv(pid)); ad=cli('verify-audit',*argv(pid))
    assert st['sandbox_turn_count']==n and ad['total_events']==n and ad['hash_chain_valid'],(st,ad)
    return dict(submitted=n,success=len(results),max_workers=workers,stored_turns=n,audit_rows=n,**dist(results))
def many():
    phases=[0,0,0]; times=[]; fail=[]
    for i in range(200):
        t=time.perf_counter()
        try:
            pid=f'program_{i:03d}'; a=engine(pid); r=locked(a); phases[0]+=1
            before=stable(r.ssot)
            b=a.run_mode_b(UPDATE); assert b.status=='RECEIPT_MERGED_L1',b.status
            assert a.store.load_latest(pid).version=='v1.1'; phases[1]+=1
            assert stable(a.store.load_version(pid,'v1.0'))==before
            assert a.store.list_versions(pid)==['v1.0','v1.1']; phases[2]+=1
        except Exception as e:
            fail.append((i,type(e).__name__,str(e)[:120]))
            if len(fail)>=3: break
        times.append((time.perf_counter()-t)*1000)
    assert not fail, (phases,fail)
    return dict(workflows=200,mode_a=phases[0],mode_b=phases[1],old_snapshot_checks=phases[2],**dist(times))
def restart():
    pid='restart'; a=engine(pid); r=locked(a)
    a.run_mode_b(UPDATE); s=a.store
    prev=[stable(s.load_version(pid,v)) for v in ['v1.0','v1.1']]
    a=engine(pid)
    assert a.ssot_controller is not None and a.ssot_controller.ssot.version=='v1.1','new SDK session not restored'
    try:
        rr=a.run_mode_a('重写会务流程，面向内部评审团队用于提交会议报告。')
        assert rr.status!='LOCKED_READY_FOR_DISPATCH',rr.status
    except (StateOrderViolationError,ValueError,RuntimeError): pass
    assert [stable(s.load_version(pid,v)) for v in ['v1.0','v1.1']]==prev and s.load_latest(pid).version=='v1.1'
    a.run_mode_b('把导出格式改成 Markdown'); assert s.load_latest(pid).version=='v1.2'
    return dict(verified=['restart-v1.1','re-init preserves both revisions','Mode B advances v1.2'])
def gatefail():
    pid='review_gate'; a=engine(pid); r=locked(a); approved=stable(a.store.load_latest(pid))
    b=a.run_mode_b('补充验收项：跨部门参会人数需由会务组复核。',is_external_release=True)
    assert b.blind_test_mandatory and b.blind_report and b.blind_report.verdict.status!='PASS',(b.status,getattr(b.blind_report,'verdict',None))
    assert stable(a.ssot_controller.ssot)==approved and stable(a.store.load_latest(pid))==approved,'mandatory review failure changed approved state'
    return dict(status=b.status)
def parity():
    samples=[('报告周五交付。','报告周五交付。',True),('会务物料预算300元。','会务物料预算500元。',False),('报告包含路线和日程。','报告包含路线和日程。',True),('餐饮费用不要超过300元。','餐饮费用超过300元。',False)]
    for i,(raw,clean,ok) in enumerate(samples):
        p=WORK/f'raw{i}.txt'; q=WORK/f'cln{i}.txt'; p.write_text(raw);q.write_text(clean)
        r=cli('diff',p,q,'--strict-exit',expect=(0 if ok else 2))
        assert bool(r['passed'])==run_a2_fidelity_diff_gate(raw,clean).passed==ok,r
    return {'cli_sdk_matched':len(samples),'positive':2,'negative':2}
def atomic_failure():
    pid='temporary_storage_error'; a=engine(pid); locked(a)
    s=a.store; approved=stable(s.load_latest(pid)); active=a.ssot_controller.ssot.version
    orig=ProjectStore._atomic_write; attempts=[]
    def fail_once(path,value):
        if P(path).name=='project_commit.json':
            attempts.append(P(path).name)
            raise OSError('synthetic unavailable persistence for this unit test')
        return orig(path,value)
    caught=None
    with patch.object(ProjectStore,'_atomic_write',staticmethod(fail_once)):
        try: a.run_mode_b(UPDATE)
        except (RuntimeError,ValueError,OSError) as e: caught=type(e).__name__
    assert attempts and caught, (attempts,caught,'documented commit boundary was not exercised')
    assert stable(a.ssot_controller.ssot)==approved and stable(s.load_latest(pid))==approved,'failed durable update altered approved state'
    fresh=engine(pid); assert stable(fresh.ssot_controller.ssot)==approved
    assert s.list_versions(pid)==['v1.0']; fresh.run_mode_b(UPDATE); assert s.load_latest(pid).version=='v1.1'
    return dict(simulated_fault='one failed local write, on authoritative project_commit.json',caught=caught,old_version=active,retry_result='v1.1')
def cache_failure():
    pid='derived_cache_error'; a=engine(pid); locked(a); s=a.store
    approved=stable(s.load_latest(pid));failed=[];orig=ProjectStore._atomic_write
    def persistent_export_failure(path,value):
        if P(path).name=='project_spec_v1.1.json':
            failed.append(P(path).name)
            raise OSError('synthetic ordinary cache write error')
        return orig(path,value)
    with patch.object(ProjectStore,'_atomic_write',staticmethod(persistent_export_failure)):
        response=a.run_mode_b(UPDATE)
        assert response.status=='RECEIPT_MERGED_L1',response.status
        assert response.cache_receipt['cache_status']=='REPAIR_PENDING',response.cache_receipt
        assert response.snapshot_path is None
        assert s.load_latest(pid).version=='v1.1'
        assert stable(s.load_version(pid,'v1.0'))==approved
        assert engine(pid).ssot_controller.ssot.version=='v1.1'
        assert not (s.project_dir(pid)/'project_spec_v1.1.json').is_file()
    assert failed,'fault boundary not exercised'
    fresh=engine(pid); actual_version=fresh.ssot_controller.ssot.version
    assert actual_version=='v1.1' and stable(s.load_version(pid,'v1.0'))==approved
    assert s.load_latest(pid).version=='v1.1'
    assert s.cache_receipt(pid)['cache_status']=='SYNCED'
    assert (s.project_dir(pid)/'project_spec_v1.1.json').is_file()
    assert s.list_versions(pid)==['v1.0','v1.1']
    return dict(committed=actual_version,old_snapshot_preserved=True,cache_failure_attempts=len(failed),cache_recovered=True,caller_receipt=response.status,initial_cache_status='REPAIR_PENDING',final_cache_status='SYNCED')
def installed_host_kit():
    target=WORK/'host_kit'; first=cli('init-host','--target',target)
    second=cli('init-host','--target',target)
    count=len(list(target.glob('**/*.md')))
    assert count>=7 and (target/'SKILL.md').exists()
    edited=target/'SKILL.md'; marker='synthetic local customization'
    edited.write_text(marker)
    retry=cli('init-host','--target',target,expect=(1,2))
    assert not retry['ok'] and edited.read_text()==marker
    assert len(second.get('files_unchanged',[]))==count,second
    return dict(packaged_markdown=count,idempotent=len(second.get('files_unchanged',[]))==count,preserves_customization=True)
def host():
    import hashlib
    def put(name,payload):
        f=WORK/(name+'.json');f.write_text(json.dumps(payload,ensure_ascii=False));return f
    pid='host_revisions'; opts=argv(pid)
    baseline='本次会务讨论，内部团队核对后提交会议纪要。'
    raw=WORK/'host-original.txt';raw.write_text(baseline)
    preflight=cli('gate-a2',*opts,'--raw-file',raw,'--cleaned-file',raw,'--strict-exit')
    pkg={'clean_receipt':preflight['clean_receipt'],'input_package_version':'v1.0','slot_1_goal_and_deliverable':{'core_goal':'编写会务纪要','deliverable_format':'内部简报'},'slot_2_audience_and_purpose':{'target_audience':'内部团队','decision_or_usage_context':'内部复核'},'slot_3_facts_and_materials':{'materials':[{'source_id':'meeting-note','content':baseline}],'staged_implicit_concerns':[]},'slot_4_constraints_and_redlines':{'must_satisfy':['保留议程'],'strictly_prohibited':['不发布人员信息'],'stop_loss_limits':['本次限一页']},'slot_5_acceptance_and_unknowns':{'acceptance_criteria':['交付一页纪要'],'unknown_handling_policy':'不确定项待会务组确认'}}
    ready=cli('gate-a3-a5',*opts,'--package-file',put('agenda',pkg),'--strict-exit')
    candidate=ready['candidate_id']; assert candidate
    review={'candidate_id':candidate,'reviewer':'synthetic-qa-reviewer','gaps':[]}
    wrong=dict(review,candidate_id='stale-meeting-draft')
    blocked=cli('gate-blind',*opts,'--gaps-file',put('old-draft',wrong),'--strict-exit',expect=2)
    missing=dict(review,gaps=[{'gap_id':'meeting-date','severity':'P0','dimension':'日期确认','description':'纪录的日期需会务组确认'}])
    decision=cli('gate-blind',*opts,'--gaps-file',put('need-date-review',missing),'--strict-exit',expect=2)
    assert decision.get('status')=='FAIL_HALT_AND_ASK',decision
    current=cli('status',*opts); assert not current.get('ssot_id'),current
    review.update(approver='synthetic-meeting-owner',resolved_gap_ids=['meeting-date'],resolution_note='会务组核对会议日期')
    ok=cli('gate-blind',*opts,'--gaps-file',put('current-draft',review),'--strict-exit','--reinspection')
    st=cli('status',*opts); sid=st['ssot_id']
    eng=engine(pid); assert eng.ssot_controller.ssot.version=='v1.0'
    file=WORK/'minutes.txt';file.write_text('会务纪要：范围与议程已由会务组核对；未定项保留待核。')
    review={'ssot_id':sid,'deliverable_sha256':hashlib.sha256(file.read_bytes()).hexdigest(),'reviewer':'synthetic-qa-reviewer','redline_1_complete_closure':True,'redline_2_transparent_evidence':True,'redline_3_honest_boundaries':True,'redline_4_actionable_low_rework':True}
    ck=put('minutes-reviewed',review)
    signed=cli('gate-output',*opts,'--deliverable-file',file,'--check-file',ck,'--strict-exit')
    assert signed.get('release_approved',signed.get('passed',False)),signed
    assert eng.run_mode_b(UPDATE).status=='RECEIPT_MERGED_L1'
    after=cli('status',*opts); assert after['ssot_id']!=sid
    stale=cli('gate-output',*opts,'--deliverable-file',file,'--check-file',ck,'--strict-exit',expect=2)
    return dict(approved_versions=eng.store.list_versions(pid),candidate_receipt=bool(candidate),old_draft_rejected=blocked.get('error_type',str(blocked)[:80]),old_output_review_rejected=stale.get('error_type',str(stale)[:80]))
if __name__=='__main__':
    check('wheel_version_outside_source',lambda: cli('--version',fmt=False))
    check('installed_wheel_host_kit',installed_host_kit)
    check('CLI_SDK_fidelity',parity)
    check('restart_preserve',restart)
    check('failed_review_rolls_back',gatefail)
    check('transient_storage_error_old_version_survives',atomic_failure)
    check('cache_write_failure_after_authoritative_commit',cache_failure)
    check('candidate_receipt_and_stale_output_rejected',host)
    check('24_requests_8_workers',lambda:pulse(24,8))
    check('100_requests_8_workers',lambda:pulse(100,8))
    check('200_isolated_two_version_workflows',many)
    save()
    sys.exit(any(t['status']!='PASS' for t in result['tests'].values()))
