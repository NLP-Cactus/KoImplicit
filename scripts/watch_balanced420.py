"""Keep the frozen CLI experiment running across subscription quota resets."""
import argparse
from datetime import datetime, timezone
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'results/runs/20261209_balanced420_cli'
QUOTA=re.compile(r'usage.?limit|rate.?limit|hit.{0,30}limit|limit.{0,30}(reach|exceed)|quota|429|한도',re.I)
LOCK=threading.Lock()
GATES={name:threading.Lock() for name in ['codex_cli','claude_cli']}
NEXT={name:0.0 for name in GATES}


def quota_error(error):
    return bool(QUOTA.search(str(error)))


def log(event,**data):
    with LOCK:
        with (RUN/'watch_events.jsonl').open('a') as f:
            f.write(json.dumps({'time':datetime.now(timezone.utc).isoformat(),'event':event,**data},ensure_ascii=False)+'\n')


class QuotaAdapter:
    def __init__(self,inner,provider):self.inner=inner;self.provider=provider
    def complete(self,request):
        while True:
            # A provider-wide gate permits one recovery probe per minute while
            # blocked; waiting workers never change the request or its answer.
            with GATES[self.provider]:
                delay=NEXT[self.provider]-time.monotonic()
                if NEXT[self.provider] and delay<=0:
                    NEXT[self.provider]=time.monotonic()+60
            if delay>0:
                time.sleep(min(delay,30));continue
            try:
                result=self.inner.complete(request)
                with GATES[self.provider]:
                    if NEXT[self.provider]:
                        NEXT[self.provider]=0
                        log('quota_recovered',provider=self.provider,model=request['model_id'])
                return result
            except Exception as error:
                if not quota_error(error):raise
                with GATES[self.provider]:
                    NEXT[self.provider]=time.monotonic()+60
                log('quota_wait',provider=self.provider,model=request['model_id'],item_id=request.get('item_id'),
                    condition=request.get('condition'),error=str(error),retry_after_seconds=60)


def worker():
    spec=importlib.util.spec_from_file_location('frozen_experiment',ROOT/'scripts/run_balanced420.py')
    experiment=importlib.util.module_from_spec(spec);spec.loader.exec_module(experiment)
    factory=experiment.get_adapter
    experiment.get_adapter=lambda provider,**options:QuotaAdapter(factory(provider,**options),provider)
    plan=experiment.read(RUN/'plan.json')
    if not (RUN/'completion.json').exists():experiment.run(plan)
    experiment.analyze(plan)


def alive(pid):
    if not pid:return False
    try:
        os.kill(pid,0)
        command=subprocess.run(['ps','-p',str(pid),'-o','command='],capture_output=True,text=True).stdout
        return 'scripts/run_balanced420.py' in command
    except ProcessLookupError:return False


def monitor(pid):
    with (RUN/'watch.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit('Experiment supervisor already running')
        log('watch_started',pid=os.getpid(),existing_runner_pid=pid,policy='both providers; quota probe after 60 seconds; cache reuse; no answer-based retries')
        while alive(pid):time.sleep(20)
        while True:
            if (RUN/'analysis.json').exists() and (RUN/'verification.json').exists():
                log('experiment_complete');return
            # Resume only quota or transient infrastructure interruptions. Never
            # turn a source-hash or analytical failure into repeated model calls.
            prior=(RUN/'execution.log').read_text() if (RUN/'execution.log').exists() else ''
            if not (RUN/'completion.json').exists() and not quota_error(prior) and 'JOB ERROR' in prior:
                log('needs_attention',reason='Non-quota shard failure; inspect execution.log');return
            log('resume_started')
            with (RUN/'supervised_execution.log').open('a') as output:
                result=subprocess.run([str(ROOT/'.venv/bin/python'),str(Path(__file__).resolve()),'--worker'],cwd=ROOT,stdout=output,stderr=subprocess.STDOUT)
            if result.returncode==0:log('experiment_complete');return
            log('needs_attention',reason='Supervised worker exited; inspect supervised_execution.log',exit_code=result.returncode)
            return


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--worker',action='store_true');parser.add_argument('--existing-pid',type=int);args=parser.parse_args()
    if args.worker:worker()
    else:monitor(args.existing_pid)
