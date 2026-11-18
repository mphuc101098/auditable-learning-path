import contextlib
import copy
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from research_plan.final_experiments import rq1_llm_timeout180_pilot as x
from research_plan.final_experiments import rq1_llm_timeout180_report as report
from research_plan.final_experiments import test_rq1_llm_env_pilot as fixtures


def result(category=x.VALID,probability=.7,latency=1000,http=200,network=1):
    return dict(category=category,text='{"probability_correct":0.7}' if category==x.VALID else '',
        probability=probability if category==x.VALID else None,latency_ms=latency,http_status=http,
        network_requests=network,outcome_uncertain=category==x.TIMEOUT,model_version=x.MODEL,
        wire_body_verified=True,wire_request_sha256='fixture',finish_reason='STOP' if category==x.VALID else None,
        input_tokens=100,output_tokens=10,thought_tokens=20,total_tokens=130)


def protocol():
    p=fixtures.protocol()
    p['config'].update(model=x.MODEL,max_output_tokens=2048)
    p['timeout_seconds']=180
    p['protocol_sha256']=x.core.digest({k:v for k,v in p.items() if k!='protocol_sha256'})
    return p


class PolicyTests(unittest.TestCase):
    def test_timeout_after_dispatch_is_terminal_exact_category(self):
        base=result('PROVIDER_TRANSPORT_ERROR',None,180001,None,1)
        base.update(outcome_uncertain=True,sdk_error='This operation was aborted',model_version=None)
        self.assertEqual(x.classify(base)['category'],x.TIMEOUT)

    def test_http_and_other_categories_are_separate(self):
        for category,expected in [('CREDENTIAL_ERROR','CREDENTIAL_ERROR'),('MODEL_UNAVAILABLE','MODEL_UNAVAILABLE'),
            ('RATE_LIMIT_ERROR','RATE_LIMIT_ERROR'),('PROVIDER_TRANSPORT_ERROR',x.HTTP_ERROR)]:
            base=result(category,None,5,500,1); base['outcome_uncertain']=False
            self.assertEqual(x.classify(base)['category'],expected)

    def test_valid_invalid_and_exhaustion_unchanged(self):
        self.assertEqual(x.classify(result())['category'],x.VALID)
        self.assertEqual(x.classify(result(x.INVALID,None))['category'],x.INVALID)
        self.assertEqual(x.classify(result(x.EXHAUSTED,None))['category'],x.EXHAUSTED)

    def test_timeout_requires_dispatched_uncertain_request(self):
        for network,uncertain in [(0,True),(1,False),(None,True)]:
            base=result('PROVIDER_TRANSPORT_ERROR',None,180001,None,network)
            base['outcome_uncertain']=uncertain
            self.assertEqual(x.classify(base)['category'],x.HTTP_ERROR)


class RunnerTests(unittest.TestCase):
    setUp=fixtures.RunnerTests.setUp

    def run_fixture(self,replies):
        call=Mock(side_effect=replies)
        with contextlib.redirect_stdout(io.StringIO()):
            state=x.run_pilot(self.directory,self.frame,self.sample,protocol(),self.membership,call)
        return state,call

    def test_timeout_stops_no_retry_and_keeps_pending(self):
        state,call=self.run_fixture([result(x.TIMEOUT,None,180001,None,1)])
        self.assertEqual(call.call_count,1); self.assertEqual(state['reason'],x.TIMEOUT)
        self.assertEqual(state['schema_retries'],0); self.assertIsNotNone(state['pending_call'])

    def test_complete_and_schema_repair(self):
        replies=[result(x.INVALID,None),result()]+[result()]*(len(self.sample)-1)
        state,call=self.run_fixture(replies)
        self.assertEqual(state['status'],'PASS'); self.assertEqual(state['schema_retries'],1)
        self.assertEqual(state['valid_targets'],len(self.sample))
        self.assertTrue(all(c.args[0]['generationConfig']['maxOutputTokens']==2048 for c in call.call_args_list))
        self.assertTrue(all('thinkingConfig' not in x.core.canonical(c.args[0]) for c in call.call_args_list))

    def test_every_terminal_error_stops_without_schema_retry(self):
        for category in x.STOP_CATEGORIES:
            with tempfile.TemporaryDirectory() as temp:
                call=Mock(return_value=result(category,None))
                with contextlib.redirect_stdout(io.StringIO()):
                    state=x.run_pilot(Path(temp),self.frame,self.sample,protocol(),self.membership,call)
                self.assertEqual(call.call_count,1); self.assertEqual(state['schema_retries'],0)

    def test_test_or_changed_input_never_dispatches(self):
        for field,value in [('learner_id',31),('model_input_sha256','bad')]:
            rows=copy.deepcopy(self.sample); rows[0][field]=value; call=Mock()
            with self.assertRaises(x.core.PilotError):
                x.run_pilot(self.directory,self.frame,rows,protocol(),self.membership,call)
            call.assert_not_called()


class ReportTests(unittest.TestCase):
    def test_latency_distribution_and_thresholds(self):
        summary=report.latency_summary([10000,30001,60001,120001,180001])
        self.assertEqual(summary['min_ms'],10000); self.assertEqual(summary['median_ms'],60001)
        self.assertEqual(summary['max_ms'],180001); self.assertEqual(summary['calls_gt_30s'],4)
        self.assertEqual(summary['calls_gt_60s'],3); self.assertEqual(summary['calls_gt_120s'],2)
        self.assertGreater(summary['p95_ms'],summary['p90_ms'])

    def test_projection_only_after_complete_pilot(self):
        state=dict(status='PASS',targets_attempted=100,total_targets=100,total_api_calls=101,
            usage=[dict(input_tokens=100,output_tokens=10,thought_tokens=20,total_tokens=130,latency_ms=1000)]*101)
        p=report.projections(state)
        self.assertEqual(p['projected_calls'],47921*1.01)
        self.assertEqual(p['projected_serial_seconds'],47921*1.01)
        self.assertEqual(p['operational_practicality'],'UNCERTAIN')
        state['status']='PARTIAL'
        self.assertIsNone(report.projections(state)['projected_calls'])


class FrozenIntegrationTests(unittest.TestCase):
    def test_only_timeout_changes_and_clean_outputs(self):
        root=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(prefix='timeout180-offline-') as temp:
            directory=x.prepare(root,Path(temp)/'pilot')
            current=x.core.read_json(directory/x.FREEZE_JSON)
            prior=x.core.read_json(root/x.previous.OUTPUT/x.previous.FREEZE_JSON)
            self.assertEqual(current['timeout_seconds'],180); self.assertEqual(prior['timeout_seconds'],60)
            for key in ('config','system_prompt','user_prompt_template','history_serialization','output_schema'):
                self.assertEqual(current[key],prior[key])
            self.assertEqual(x.core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json'),x.core.read_json(root/x.previous.OUTPUT/'OUTBOUND_REQUEST_ALLOWLIST.json'))
            self.assertTrue(x.core.read_json(directory/'PRIOR_2048_PARTIAL_RUN_RETIREMENT.json')['RETIRED_AS_FINAL_VALIDATION_PILOT'])
            def fake(body):
                r=result(); r['wire_request_sha256']=x.core.digest(body); return r
            with contextlib.redirect_stdout(io.StringIO()):
                state=x.execute(root,directory,call=fake)
            report.write_reports(root,directory,update_root=False)
            manifest=x.core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
            self.assertEqual(state['valid_targets'],100); self.assertFalse(manifest['historical_outputs_mixed'])
            self.assertEqual(manifest['full_test_exposure'],dict(learners=0,interactions=0))
            self.assertIn('STEP 12M', (directory/'NEXT_REQUEST_DRAFT.md').read_text(encoding='utf-8'))
            with self.assertRaises(x.core.PilotError):
                x.execute(root,directory,call=lambda body:self.fail('replay'))
            x.verify(root,directory)


if __name__=='__main__':
    unittest.main()
