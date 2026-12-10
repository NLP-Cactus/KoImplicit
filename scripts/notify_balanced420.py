"""Notify this Mac once the supervised experiment and saved analysis finish."""
import fcntl
import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'results/runs/20261209_balanced420_cli'


def main():
    with (RUN/'notification.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        if (RUN/'notification_sent.json').exists():return
        while True:
            if all((RUN/p).exists() for p in ['completion.json','analysis.json','verification.json']):
                verified=json.loads((RUN/'verification.json').read_text())
                if verified.get('jobs')==5040 and verified.get('source_hashes_match'):
                    message='420개 × 4모델 × 3조건 실험 및 결과 저장이 완료됐습니다. results/analysis/balanced420_cli.html을 확인하세요.'
                    result=subprocess.run(['/usr/bin/osascript','-e','on run argv\ndisplay notification (item 1 of argv) with title "KoImplicit 실험 완료" sound name "Glass"\nend run',message],capture_output=True,text=True)
                    (RUN/'notification_sent.json').write_text(json.dumps({'at':datetime.now(timezone.utc).isoformat(),'channel':'local macOS notification','osascript_exit_code':result.returncode,'stderr':result.stderr,'note':'Delivery visibility depends on macOS notification permissions; no automatic chat message was sent.'},ensure_ascii=False,indent=2)+'\n')
                    return
            time.sleep(30)


if __name__=='__main__':main()
