"""Quota waits reuse the same request; unrelated failures are not retried."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location('watch420',ROOT/'scripts/watch_balanced420.py')
WATCH=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(WATCH)


class QuotaResume(unittest.TestCase):
    def test_quota_resume_both_providers(self):
        for provider in ('codex_cli','claude_cli'):
            with self.subTest(provider=provider):
                request={'model_id':'test-model','item_id':'test','condition':'full_mcq'}
                class Fake:
                    def __init__(self):self.calls=[]
                    def complete(self,value):
                        self.calls.append(value)
                        if len(self.calls)==1:raise RuntimeError("You've hit your usage limit; resets later")
                        return {'raw_text':'saved-answer'}
                inner=Fake();WATCH.NEXT[provider]=0
                def release(_):WATCH.NEXT[provider]=0
                with patch.object(WATCH,'log'),patch.object(WATCH.time,'sleep',side_effect=release) as sleep:
                    result=WATCH.QuotaAdapter(inner,provider).complete(request)
                self.assertEqual(result,{'raw_text':'saved-answer'})
                self.assertEqual(len(inner.calls),2)
                self.assertIs(inner.calls[0],inner.calls[1])
                sleep.assert_called()

    def test_unrelated_failure_propagates(self):
        class Fake:
            def complete(self,_):raise RuntimeError('Model identity mismatch')
        WATCH.NEXT['codex_cli']=0
        with patch.object(WATCH.time,'sleep') as sleep,self.assertRaisesRegex(RuntimeError,'identity'):
            WATCH.QuotaAdapter(Fake(),'codex_cli').complete({'model_id':'test'})
        sleep.assert_not_called()


if __name__=='__main__':unittest.main()
