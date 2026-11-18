import contextlib
import copy
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch
from research_plan.final_experiments import rq1_llm_2048_pilot as w
from research_plan.final_experiments import rq1_llm_2048_report as report
from research_plan.final_experiments import test_rq1_llm_env_pilot as fixtures


def response(text='{"probability_correct":0.7}',finish='STOP',model='gemini-3.7-flash'):
    raw={'candidates':[{'content':{'parts':[{'text':text}]},'finishReason':finish}],
         'modelVersion':model,'usageMetadata':{'promptTokenCount':100,'candidatesTokenCount':10,'totalTokenCount':130,'thoughtsTokenCount':20}}
    return dict(raw_response=raw,http_status=200,finish_reason=finish,model_version=model,
        text=text,network_requests=1,wire_body_verified=True,wire_request_sha256='fixture',
        latency_ms=10,input_tokens=100,output_tokens=10,thought_tokens=20,total_tokens=130,
        outcome_uncertain=False,category='PROVIDER_TRANSPORT_ERROR')


def frozen():
    p=fixtures.protocol()
    p['config'].update(model=w.MODEL,max_output_tokens=2048)
    p['protocol_sha256']=w.core.digest({k:v for k,v in p.items() if k!='protocol_sha256'})
    return p


class ClassificationTests(unittest.TestCase):
    def test_max_tokens_empty_or_incomplete_is_exhaustion(self):
        for text in ('','   ','{"probability_correct":','```json\n{"probability_correct":0.7}\n```'):
            self.assertEqual(w.classify(response(text,'MAX_TOKENS'))['category'],w.EXHAUSTED)

    def test_max_tokens_with_usable_strict_probability_is_valid(self):
        self.assertEqual(w.classify(response(finish='MAX_TOKENS'))['category'],w.VALID)

    def test_visible_invalid_only_is_schema_retry_candidate(self):
        for text in ('prose','{}','{"probability_correct":true}','{"probability_correct":1.1}'):
            self.assertEqual(w.classify(response(text))['category'],w.INVALID)
        self.assertEqual(w.classify(response(''))['category'],'PROVIDER_TRANSPORT_ERROR')

    def test_provider_errors_precede_exhaustion_or_schema(self):
        for status,expected in [(401,'CREDENTIAL_ERROR'),(403,'CREDENTIAL_ERROR'),(429,'RATE_LIMIT_ERROR'),(500,'PROVIDER_TRANSPORT_ERROR')]:
            r=response('', 'MAX_TOKENS'); r['http_status']=status
            self.assertEqual(w.classify(r)['category'],expected)
        self.assertEqual(w.classify(response('Model is unavailable'))['category'],'MODEL_UNAVAILABLE')
        self.assertEqual(w.classify(response('Provider error: upstream error'))['category'],'PROVIDER_TRANSPORT_ERROR')

    def test_metadata_and_wire_fail_closed(self):
        for model in (None,'gemini-3.5-flash'):
            self.assertEqual(w.classify(response('', 'MAX_TOKENS',model))['category'],'PROVIDER_TRANSPORT_ERROR')
        r=response(); r['technical_detail']='WIRE_CONTRACT_NOT_VERIFIED'
        self.assertEqual(w.classify(r)['category'],'PROVIDER_TRANSPORT_ERROR')
        r=response(); r['raw_response']={'error':{'code':401,'message':'invalid key'}}
        self.assertEqual(w.classify(r)['category'],'CREDENTIAL_ERROR')

    def test_thought_only_is_not_visible_output(self):
        r=response(); r['raw_response']['candidates'][0]['content']['parts']=[{'text':'{"probability_correct":0.7}','thought':True}]
        r['raw_response']['candidates'][0]['finishReason']='MAX_TOKENS'
        self.assertEqual(w.classify(r)['category'],w.EXHAUSTED)


class RunnerTests(unittest.TestCase):
    setUp=fixtures.RunnerTests.setUp

    def run_fixture(self,replies):
        call=Mock(side_effect=replies)
        with contextlib.redirect_stdout(io.StringIO()):
            state=w.run_pilot(self.directory,self.frame,self.sample,frozen(),self.membership,call)
        return state,call

    def test_complete_no_old_predictions_and_one_shot(self):
        state,call=self.run_fixture([w.classify(response())]*len(self.sample))
        self.assertEqual(state['status'],'PASS'); self.assertEqual(state['valid_targets'],len(self.sample))
        self.assertEqual(call.call_count,len(self.sample))
        self.assertTrue(all(r['llm_probability']==.7 for r in state['rows']))
        with self.assertRaises(w.core.PilotError):
            w.run_pilot(self.directory,self.frame,self.sample,frozen(),self.membership,call)

    def test_all_technical_categories_stop_without_retry(self):
        for category in w.STOP_CATEGORIES:
            with tempfile.TemporaryDirectory() as temp:
                call=Mock(return_value=dict(category=category,text='',probability=None,network_requests=1))
                with contextlib.redirect_stdout(io.StringIO()):
                    state=w.run_pilot(Path(temp),self.frame,self.sample,frozen(),self.membership,call)
                self.assertEqual(call.call_count,1)
                self.assertEqual(state['error_counts'][category],1)
                self.assertEqual(state['schema_retries'],0); self.assertEqual(state['schema_invalid_outputs'],0)

    def test_exhaustion_after_two_valid_targets(self):
        s,c=self.run_fixture([w.classify(response())]*2+[w.classify(response('', 'MAX_TOKENS'))])
        self.assertEqual((s['status'],s['valid_targets'],c.call_count),('PARTIAL',2,3))
        self.assertEqual(s['reason'],w.EXHAUSTED); self.assertEqual(s['schema_retries'],0)

    def test_one_schema_repair_keeps_budget_and_no_labels(self):
        s,c=self.run_fixture([w.classify(response('prose'))]+[w.classify(response())]*len(self.sample))
        self.assertEqual(s['schema_retries'],1); self.assertEqual(s['status'],'PASS')
        for invocation in c.call_args_list:
            body=invocation.args[0]
            self.assertEqual(body['generationConfig']['maxOutputTokens'],2048)
            for key in ('actual_outcome','learner_id','bkt_probability','frozen_bkt_probability','thinkingConfig'):
                self.assertNotIn(key,w.core.canonical(body))

    def test_exhaustion_during_schema_repair_does_not_count_final_invalid(self):
        s,c=self.run_fixture([w.classify(response('prose')),w.classify(response('', 'MAX_TOKENS'))])
        self.assertEqual(c.call_count,2); self.assertEqual(s['reason'],w.EXHAUSTED)
        self.assertEqual(s['final_schema_invalid_targets'],0)

    def test_final_invalid_rate_stops(self):
        s,c=self.run_fixture([w.classify(response('prose'))]*2)
        self.assertEqual(c.call_count,2); self.assertEqual(s['valid_targets'],0)
        self.assertEqual(s['reason'],'FINAL_SCHEMA_INVALID_RATE_EXCEEDS_10_PERCENT')

    def test_forbidden_test_or_changed_payload_never_dispatches(self):
        for field,value in [('learner_id',31),('model_input_sha256','bad')]:
            rows=copy.deepcopy(self.sample); rows[0][field]=value; call=Mock()
            with self.assertRaises(w.core.PilotError):
                w.run_pilot(self.directory,self.frame,rows,frozen(),self.membership,call)
            call.assert_not_called()

    def test_unexpected_exception_has_no_secret_and_no_retry(self):
        s,c=self.run_fixture([RuntimeError('fixture-secret')])
        self.assertEqual(c.call_count,1); self.assertNotIn('fixture-secret',json.dumps(s))
        self.assertIsNotNone(s['pending_call'])


class ReportTests(unittest.TestCase):
    def test_projection_uses_per_target_totals_with_retry_and_no_test_load(self):
        state=dict(status='PASS',targets_attempted=100,total_targets=100,total_api_calls=101,
            usage=[dict(input_tokens=100,output_tokens=10,thought_tokens=20,total_tokens=130,latency_ms=10)]*101)
        p=report.projections(state)
        self.assertEqual(p['base_interactions'],47921)
        self.assertAlmostEqual(p['projected_calls'],47921*1.01)
        self.assertAlmostEqual(p['projected_input_tokens'],47921*101)
        state['usage'][0]['thought_tokens']=None
        self.assertIsNone(report.projections(state)['projected_thought_tokens'])
        state['status']='PARTIAL'
        self.assertIsNone(report.projections(state)['projected_input_tokens'])


class FrozenIntegrationTests(unittest.TestCase):
    def test_clean_100_row_run_and_exhaustion_reports(self):
        root=Path(__file__).resolve().parents[2]
        for exhaust in (False,True,'provider'):
            with self.subTest(exhaust=exhaust),tempfile.TemporaryDirectory(prefix='2048-offline-') as temp:
                directory=w.prepare(root,Path(temp)/'pilot')
                protocol=w.core.read_json(directory/w.FREEZE_JSON)
                self.assertEqual(protocol['config']['max_output_tokens'],2048)
                self.assertEqual((directory/'PILOT_SAMPLE_FREEZE.json').read_bytes(),(root/w.previous.OUTPUT/'PILOT_SAMPLE_FREEZE.json').read_bytes())
                self.assertTrue(w.core.read_json(directory/'PRIOR_PARTIAL_RUN_RETIREMENT.json')['RETIRED_AS_CONFIRMATORY_PILOT'])
                def fake(body):
                    r=response('' if exhaust else '{"probability_correct":0.7}','MAX_TOKENS' if exhaust else 'STOP')
                    if exhaust=='provider':
                        r['http_status']=401
                    r['wire_request_sha256']=w.core.digest(body)
                    return w.classify(r)
                with contextlib.redirect_stdout(io.StringIO()):
                    state=w.execute(root,directory,call=fake)
                report.write_reports(root,directory,update_root=False)
                fake_root=Path(temp)/'project'
                fake_root.mkdir()
                (fake_root/'PIPELINE_PROGRESS.md').write_text('Original RQ1 CLOSED_IMMUTABLE\n')
                verify=w.verify
                with patch.object(w,'verify',side_effect=lambda _root,d:verify(root,d)):
                    report.write_reports(fake_root,directory,update_root=True)
                    report.write_reports(fake_root,directory,update_root=True)
                self.assertEqual((fake_root/'PIPELINE_PROGRESS.md').read_text().count('<!-- STEP12LW:START -->'),1)
                manifest=w.core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
                self.assertEqual(state['total_api_calls'],1 if exhaust else 100)
                self.assertEqual(state['valid_targets'],0 if exhaust else 100)
                self.assertEqual(manifest['full_test_exposure'],dict(learners=0,interactions=0))
                self.assertTrue(all(m['paired_n']==100 for m in manifest['metrics']))
                self.assertEqual(manifest['prior_512_outputs_mixed'],False)
                draft=(directory/'NEXT_REQUEST_DRAFT.md').read_text(encoding='utf-8')
                self.assertIn('HUMAN TECHNICAL REVIEW' if exhaust=='provider' else 'STEP 12L-X' if exhaust else 'STEP 12M',draft)
                self.assertIn('DO NOT EXECUTE',draft)
                text=(directory/report.REPORT).read_text(encoding='utf-8')
                self.assertIn('Thinking configuration change = NO',text)
                for name,sha in manifest['output_sha256'].items():
                    self.assertEqual(w.core.file_sha(directory/name),sha)
                with zipfile.ZipFile(directory/'PILOT_PACKAGE.zip') as archive:
                    for name in archive.namelist():
                        self.assertEqual(archive.read(name),(directory/name).read_bytes())
                with self.assertRaises(w.core.PilotError):
                    w.execute(root,directory,call=lambda body:self.fail('one-shot replay'))
                w.verify(root,directory)


if __name__=='__main__':
    unittest.main()
