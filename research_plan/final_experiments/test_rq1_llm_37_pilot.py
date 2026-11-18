import contextlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from research_plan.final_experiments import rq1_llm_37_pilot as p


def response(text='{"probability_correct":0.7}', version='gemini-3.7-flash'):
    return dict(sdk_status='RETURNED',network_requests=1,wire_body_verified=True,http_status=200,
        sdk_response={'candidates':[{'content':{'parts':[{'text':text}]},'finishReason':'STOP'}],
        'modelVersion':version},latency_ms=1)


class RevisionTests(unittest.TestCase):
    def test_only_exact_37_metadata_accepted(self):
        result=p.classify(response())
        self.assertEqual(result['category'],p.old.VALID)
        self.assertFalse(result['requested_reported_model_mismatch'])
        self.assertFalse(result['provider_model_provenance_verified'])
        for version in (None,'gemini-3.5-flash','other'):
            result=p.classify(response(version=version))
            self.assertEqual(result['category'],'PROVIDER_TRANSPORT_ERROR')
            self.assertIsNone(result['probability'])

    def test_fenced_json_not_repaired_locally(self):
        self.assertEqual(p.classify(response('```json\n{"probability_correct":0.7}\n```'))['category'],p.old.INVALID)

    def test_provider_notice_is_technical_not_schema(self):
        self.assertEqual(p.classify(response('Model is unavailable',None))['category'],'MODEL_UNAVAILABLE')

    def test_wire_mismatch_fails_closed(self):
        result=response()
        result['wire_request_sha256']='incorrect'
        self.assertEqual(p.checked_result({},result)['category'],'PROVIDER_TRANSPORT_ERROR')

    def test_frozen_env_pair_with_explicit_model_override(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'.env.local').write_text('GEMINI_API_KEY=fixture-secret\nGEMINI_BASE_URL=https://api.shopaikey.com\nGEMINI_MODEL=gemini-3.5-flash\nDEEPSEEK_API_KEY=do-not-use\n')
            config,key,base=p.configuration(root)
            self.assertEqual(config['model'],p.MODEL)
            self.assertEqual(config['env_model_before_override'],'gemini-3.5-flash')
            self.assertEqual(key,'fixture-secret')
            self.assertEqual(base,'https://api.shopaikey.com')


class OfflinePipelineTests(unittest.TestCase):
    def test_full_validation_pipeline_no_network_and_replay_blocked(self):
        root=Path(__file__).resolve().parents[2]
        calls=[]
        def fake(body):
            calls.append(p.core.digest(body))
            raw=response()
            raw['wire_request_sha256']=p.core.digest(body)
            return p.checked_result(body,raw)
        with tempfile.TemporaryDirectory(prefix='37-offline-') as temp:
            directory=p.prepare(root,Path(temp)/'pilot')
            protocol=p.core.read_json(directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json')
            self.assertEqual(protocol['config']['model'],p.MODEL)
            self.assertEqual(protocol['reported_version_allowlist'],[p.MODEL])
            self.assertEqual(p.core.file_sha(directory/'PILOT_SAMPLE_FREEZE.json'),p.core.file_sha(root/p.previous.OUTPUT/'PILOT_SAMPLE_FREEZE.json'))
            self.assertEqual(p.core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json'),p.core.read_json(root/p.previous.OUTPUT/'OUTBOUND_REQUEST_ALLOWLIST.json'))
            with contextlib.redirect_stdout(io.StringIO()):
                p.execute(root,directory,call=fake)
            p.reports(root,directory,update_root=False)
            state=p.core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
            self.assertEqual(state['status'],'PASS')
            self.assertEqual(state['valid_targets'],100)
            self.assertEqual(len(calls),100)
            self.assertEqual(state['actual_network_requests'],100)
            self.assertEqual(state['prior_gateway_calls'],5)
            self.assertEqual(state['full_test_exposure'],dict(learners=0,interactions=0))
            text=(directory/p.REPORT).read_text(encoding='utf-8')
            self.assertIn('Explicit model revision: gemini-3.5-flash -> gemini-3.7-flash',text)
            self.assertIn('Prior gateway validation calls = 5',text)
            for name,sha in state['output_sha256'].items():
                self.assertEqual(p.core.file_sha(directory/name),sha)
            with zipfile.ZipFile(directory/'PILOT_PACKAGE.zip') as archive:
                for name in archive.namelist():
                    self.assertEqual(archive.read(name),(directory/name).read_bytes())
            with self.assertRaises(p.core.PilotError):
                p.execute(root,directory,call=lambda body:self.fail('replay'))
            p.verify(root,directory)


if __name__=='__main__':
    unittest.main()
