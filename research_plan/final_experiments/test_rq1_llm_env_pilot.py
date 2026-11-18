"""Step 12L-V regression tests. Every provider response is a local fixture."""
import copy
import json
import os
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

import pandas as pd

from research_plan.final_experiments import rq1_llm_pilot as core
from research_plan.final_experiments import rq1_llm_env_pilot as envpilot


def config():
    return envpilot.read_configuration({'GEMINI_BASE_URL':'https://gateway.example',
        'GEMINI_API_KEY':'fixture-secret', 'GEMINI_MODEL':'gemini-3.5-flash'})


def protocol():
    return envpilot.revise_protocol(core.freeze_protocol(config()[0]), config()[0])


def envelope(text='{"probability_correct":0.7}'):
    return {'candidates':[{'content':{'parts':[{'text':text}]},'finishReason':'STOP'}],
            'usageMetadata':{'promptTokenCount':20,'candidatesTokenCount':6},'modelVersion':'fixture'}


class ClassificationTests(unittest.TestCase):
    def test_provider_categories_never_become_schema_invalid(self):
        cases=[(401,{},'CREDENTIAL_ERROR'),(403,{},'CREDENTIAL_ERROR'),
               (429,{},'RATE_LIMIT_ERROR'),(500,{},'PROVIDER_TRANSPORT_ERROR'),
               (404,{'error':{'message':'model not found'}},'MODEL_UNAVAILABLE'),
               (200,{'error':{'code':401,'message':'API key invalid'}},'CREDENTIAL_ERROR'),
               (200,{'error':{'message':'model unavailable'}},'MODEL_UNAVAILABLE'),
               (200,{'error':{'code':'NOT_FOUND','message':'unknown model'}},'MODEL_UNAVAILABLE'),
               (200,envelope('Gemini 3.5 Flash is no longer available. Please switch model.'),'MODEL_UNAVAILABLE'),
               (200,envelope('Unknown model'),'MODEL_UNAVAILABLE'),
               (200,envelope('Provider error: upstream service unavailable'),'PROVIDER_TRANSPORT_ERROR'),
               (200,{},'PROVIDER_TRANSPORT_ERROR'),(200,[], 'PROVIDER_TRANSPORT_ERROR'),
               (200,{'promptFeedback':{'blockReason':'SAFETY'}},'PROVIDER_TRANSPORT_ERROR')]
        for status,raw,expected in cases:
            with self.subTest(status=status,raw=raw):
                self.assertEqual(envpilot.classify(raw,status)['category'],expected)

    def test_only_real_model_text_can_use_schema_repair(self):
        for text in ('prose','{}','{"probability_correct":true}',
                     '{"probability_correct":1.01}','{"probability_correct":"0.7"}'):
            self.assertEqual(envpilot.classify(envelope(text),200)['category'],
                             'SUCCESSFUL_MODEL_RESPONSE_BUT_SCHEMA_INVALID')
        for p in (0,.7,1):
            result=envpilot.classify(envelope(json.dumps({'probability_correct':p})),200)
            self.assertEqual(result['category'],'VALID_MODEL_PROBABILITY')
            self.assertEqual(result['probability'],p)

    def test_configuration_priority_and_incomplete_dedicated_config(self):
        env={'GEMINI_BASE_URL':'https://old.example','GEMINI_API_KEY':'old',
             'GEMINI_MODEL':'old','RQ1_LLM_BASE_URL':'https://new.example',
             'RQ1_LLM_API_KEY':'new','RQ1_LLM_MODEL':'model-env'}
        cfg,key,base=envpilot.read_configuration(env)
        self.assertEqual((cfg['provider_hostname'],cfg['model'],key,base),
                         ('new.example','model-env','new','https://new.example'))
        self.assertEqual(cfg['configuration_variables'],['RQ1_LLM_BASE_URL','RQ1_LLM_API_KEY','RQ1_LLM_MODEL'])
        del env['RQ1_LLM_API_KEY']
        with self.assertRaises(core.PilotError):
            envpilot.read_configuration(env)

    def test_unsafe_or_missing_endpoint_is_not_replaced(self):
        for url in ('','http://bad.example','https://x.example?key=x','https://user:[redacted-contact]'):
            with self.assertRaises(core.PilotError):
                envpilot.read_configuration({'GEMINI_API_KEY':'x','GEMINI_MODEL':'x','GEMINI_BASE_URL':url})

    def test_request_semantics_remain_unchanged(self):
        old=core.freeze_protocol(config()[0])
        revised=envpilot.revise_protocol(old,config()[0])
        payload={'history':[{'sequence_order':1,'skill_id':9,'outcome':0}],'target_skill_id':8}
        for retry in (False,True):
            self.assertEqual(core.make_request_body(old,payload,retry),core.make_request_body(revised,payload,retry))

    def test_transport_sends_only_to_configured_endpoint_and_redacts(self):
        cfg,key,base=config()
        response=Mock()
        response.__enter__=Mock(return_value=response)
        response.__exit__=Mock(return_value=False)
        response.status=200
        response.read.return_value=json.dumps(envelope('fixture-secret')).encode()
        opener=Mock()
        opener.open.return_value=response
        with patch.object(envpilot.urllib.request,'build_opener',return_value=opener):
            result=envpilot.provider_call({},cfg,key,base)
        request=opener.open.call_args.args[0]
        self.assertEqual(request.full_url,'https://gateway.example/v1beta/models/gemini-3.5-flash:generateContent')
        self.assertNotIn(key,json.dumps(result))
        self.assertIsNone(result['total_tokens'])
        self.assertEqual(opener.open.call_args.kwargs['timeout'],60)

    def test_transport_timeout_http_and_invalid_envelopes(self):
        cfg,key,base=config()
        for error,category in [(TimeoutError(key),'PROVIDER_TRANSPORT_ERROR'),
            (urllib.error.HTTPError(base,401,'bad',{},None),'CREDENTIAL_ERROR'),
            (urllib.error.HTTPError(base,429,'bad',{},None),'RATE_LIMIT_ERROR'),
            (core.PilotError('API_REDIRECT_REJECTED'),'PROVIDER_TRANSPORT_ERROR')]:
            with patch.object(envpilot.urllib.request,'build_opener') as build:
                build.return_value.open.side_effect=error
                result=envpilot.provider_call({},cfg,key,base)
            self.assertEqual(result['category'],category)
            self.assertNotIn(key,json.dumps(result))


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.frame=pd.DataFrame([dict(student_id=learner,skill_id=2,interaction_order=i,
            event_sequence_index=i,correct=i%2,learner_split='validation',bkt_probability=.6)
            for learner in (11,12) for i in range(1,4)])
        self.sample=core.select_sample(self.frame)
        self.membership={'validation':[11,12],'train':[21],'test':[31]}
        self.tmp=tempfile.TemporaryDirectory()
        self.directory=Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def run_fixture(self,replies):
        call=Mock(side_effect=replies)
        state=envpilot.run_pilot(self.directory,self.frame,self.sample,protocol(),self.membership,call)
        return state,call

    def test_first_provider_failure_stops_one_call_no_schema_retry(self):
        for category in envpilot.TECHNICAL:
            with tempfile.TemporaryDirectory() as tmp:
                call=Mock(return_value={'category':category,'text':'','latency_ms':2})
                s=envpilot.run_pilot(Path(tmp),self.frame,self.sample,protocol(),self.membership,call)
                self.assertEqual(call.call_count,1)
                self.assertEqual(s['schema_retries'],0)
                self.assertEqual(s['schema_invalid_outputs'],0)
                self.assertEqual(s['successful_model_responses'],0)
                self.assertEqual(s['status'],'BLOCKED')
                self.assertEqual(s['preflight_status'],'FAILED')

    def test_valid_preflight_is_included_not_repeated(self):
        s,call=self.run_fixture([envpilot.classify(envelope(),200)]*len(self.sample))
        self.assertEqual(s['status'],'PASS')
        self.assertEqual(call.call_count,len(self.sample))
        self.assertEqual(s['valid_targets'],len(self.sample))
        self.assertEqual(s['preflight_status'],'PASS')
        with self.assertRaises(core.PilotError):
            envpilot.run_pilot(self.directory,self.frame,self.sample,protocol(),self.membership,call)

    def test_schema_repair_once_and_safe_body(self):
        invalid=envpilot.classify(envelope('prose'),200)
        valid=envpilot.classify(envelope(),200)
        s,call=self.run_fixture([invalid]+[valid]*len(self.sample))
        self.assertEqual(s['schema_retries'],1)
        self.assertEqual(s['schema_invalid_outputs'],1)
        self.assertEqual(s['status'],'PASS')
        repair=core.canonical(call.call_args_list[1].args[0])
        for forbidden in ('actual_outcome','learner_id','bkt_probability','frozen_bkt_probability'):
            self.assertNotIn(forbidden,repair)

    def test_provider_failure_during_repair_not_final_schema_invalid(self):
        s,call=self.run_fixture([envpilot.classify(envelope('prose'),200),
                                {'category':'MODEL_UNAVAILABLE','text':''}])
        self.assertEqual(call.call_count,2)
        self.assertEqual(s['schema_invalid_outputs'],1)
        self.assertEqual(s['final_schema_invalid_targets'],0)
        self.assertEqual(s['error_counts']['MODEL_UNAVAILABLE'],1)

    def test_invalid_rate_stops_without_imputation(self):
        s,call=self.run_fixture([envpilot.classify(envelope('prose'),200)]*2)
        self.assertEqual(call.call_count,2)
        self.assertEqual(s['reason'],'FINAL_SCHEMA_INVALID_RATE_EXCEEDS_10_PERCENT')
        self.assertEqual(s['valid_targets'],0)
        self.assertIsNone(s['rows'][0]['llm_probability'])

    def test_no_test_or_changed_history_can_dispatch(self):
        for mutate in ('test','hash'):
            rows=copy.deepcopy(self.sample)
            rows[0]['learner_id' if mutate=='test' else 'model_input_sha256']=31 if mutate=='test' else 'bad'
            call=Mock()
            with self.assertRaises(core.PilotError):
                envpilot.run_pilot(self.directory,self.frame,rows,protocol(),self.membership,call)
            call.assert_not_called()

    def test_unexpected_failure_is_safe_and_cannot_retry(self):
        s,call=self.run_fixture([RuntimeError('do not log fixture-secret')])
        self.assertEqual(call.call_count,1)
        self.assertEqual(s['reason'],'PROVIDER_TRANSPORT_ERROR')
        self.assertNotIn('fixture-secret',json.dumps(s))


class FrozenIntegrationTests(unittest.TestCase):
    def test_exact_sample_reuse_and_mock_complete_or_blocked_handoff(self):
        from research_plan.final_experiments.rq1_llm_env_report import write_reports,REPORT
        root=Path(__file__).resolve().parents[2]
        fixture={'GEMINI_BASE_URL':'https://gateway.example','GEMINI_API_KEY':'fixture-secret',
                 'GEMINI_MODEL':'gemini-3.5-flash'}
        for technical in (False,True):
            with self.subTest(technical=technical),tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,fixture,clear=True):
                directory=envpilot.prepare(root,Path(tmp)/'pilot')
                self.assertEqual(directory,envpilot.prepare(root,directory))
                frozen=core.read_json(directory/'PILOT_SAMPLE_FREEZE.json')
                self.assertEqual(core.digest(frozen['rows']),envpilot.SAMPLE_SHA)
                self.assertEqual(len(frozen['rows']),100)
                self.assertEqual((directory/'PILOT_SAMPLE_FREEZE.json').read_bytes(),
                                 (root/envpilot.parent.OUTPUT/'PILOT_SAMPLE_FREEZE.json').read_bytes())
                result=envpilot.classify(envelope('Gemini 3.5 Flash is no longer available.' if technical
                                                else '{"probability_correct":0.7}'),200)
                with patch.object(envpilot,'provider_call',return_value=result) as call:
                    state=envpilot.execute(root,directory)
                    self.assertEqual(call.call_count,1 if technical else 100)
                    with self.assertRaises(core.PilotError):
                        envpilot.execute(root,directory)
                    self.assertEqual(call.call_count,1 if technical else 100)
                write_reports(root,directory,update_root=False)
                self.assertEqual(state['status'],'BLOCKED' if technical else 'PASS')
                text=(directory/REPORT).read_text()
                self.assertIn('Final TEST exposure = 0 learners / 0 interactions',text)
                self.assertIn('Superiority claimed = NO',text)
                if technical:
                    self.assertIn('Schema-invalid outputs = 0',text)
                    self.assertFalse(core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')['metrics'])
                else:
                    metrics=core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')['metrics']
                    self.assertTrue(all(m['paired_n']==100 for m in metrics))
                with zipfile.ZipFile(directory/'PILOT_PACKAGE.zip') as z:
                    self.assertIsNone(z.testzip())
                    self.assertIn(REPORT,z.namelist())
                envpilot.verify(root,directory)
                with patch.dict(os.environ,{'GEMINI_MODEL':'changed-model'}):
                    with self.assertRaises(core.PilotError):
                        envpilot.execute(root,directory)
                (directory/'MODEL_INPUTS.jsonl').write_text('tampered')
                with self.assertRaises(core.PilotError):
                    envpilot.verify(root,directory)


if __name__=='__main__':
    unittest.main()
