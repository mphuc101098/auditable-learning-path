import contextlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from research_plan.final_experiments import rq1_llm_env_pilot as previous
from research_plan.final_experiments import rq1_llm_sdk_pilot as sdk


def response(text='{"probability_correct":0.7}',version='gemini-3.7-flash'):
    return dict(sdk_status='RETURNED',network_requests=1,wire_body_verified=True,
        http_status=200,sdk_response={'candidates':[{'content':{'parts':[{'text':text}]},'finishReason':'STOP'}],
        'modelVersion':version},latency_ms=1)


class SdkPolicyTests(unittest.TestCase):
    def test_known_gateway_metadata_disclosed_not_silent_client_substitution(self):
        result=sdk.classify_sdk(response())
        self.assertEqual(result['category'],previous.VALID)
        self.assertTrue(result['requested_reported_model_mismatch'])
        self.assertFalse(result['provider_model_provenance_verified'])

    def test_missing_or_unapproved_version_stops_before_schema_repair(self):
        for version in (None,'other-model'):
            result=sdk.classify_sdk(response('prose',version))
            self.assertEqual(result['category'],'PROVIDER_TRANSPORT_ERROR')
            self.assertEqual(result['technical_detail'],'MODEL_IDENTITY_NOT_IN_FROZEN_POLICY')

    def test_known_version_with_fenced_json_remains_invalid(self):
        self.assertEqual(sdk.classify_sdk(response('```json\n{"probability_correct":0.7}\n```'))['category'],previous.INVALID)

    def test_model_unavailable_does_not_become_missing_version_or_schema(self):
        result=sdk.classify_sdk(response('Gemini 3.5 Flash is no longer available.',None))
        self.assertEqual(result['category'],'MODEL_UNAVAILABLE')

    def test_http_or_transport_error_never_enters_schema_retry(self):
        for status,expected in [(401,'CREDENTIAL_ERROR'),(429,'RATE_LIMIT_ERROR'),(None,'PROVIDER_TRANSPORT_ERROR')]:
            result=sdk.classify_sdk(dict(sdk_status='ERROR',http_status=status,network_requests=1,latency_ms=2))
            self.assertEqual(result['category'],expected)
            self.assertIsNone(result['input_tokens'])

    def test_model_changes_within_run_stop(self):
        guard=sdk.ModelGuard()
        first=guard.apply(sdk.classify_sdk(response()))
        self.assertEqual(first['category'],previous.VALID)
        second=guard.apply(sdk.classify_sdk(response(version='gemini-3.5-flash')))
        self.assertEqual(second['category'],'PROVIDER_TRANSPORT_ERROR')
        self.assertEqual(second['technical_detail'],'MODEL_VERSION_CHANGED_WITHIN_RUN')


class OfflinePipelineTests(unittest.TestCase):
    def test_frozen_sample_to_report_with_fake_provider_and_no_network(self):
        root=Path(__file__).resolve().parents[2]
        calls=[]
        def fake_call(body):
            calls.append(sdk.core.digest(body))
            result=sdk.classify_sdk(response())
            result['wire_request_sha256']=sdk.core.digest(body)
            return result
        with tempfile.TemporaryDirectory(prefix='sdk-offline-') as temp:
            directory=sdk.prepare(root,Path(temp)/'pilot')
            with contextlib.redirect_stdout(io.StringIO()):
                sdk.execute(root,directory,call=fake_call)
            sdk.reports(root,directory,update_root=False)
            state=sdk.core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
            self.assertEqual(state['status'],'PASS')
            self.assertEqual(state['valid_targets'],100)
            self.assertEqual(state['total_api_calls'],100)
            self.assertEqual(len(calls),100)
            self.assertEqual(state['full_test_exposure'],dict(learners=0,interactions=0))
            self.assertEqual(state['prior_gateway_calls'],4)
            self.assertEqual(state['reported_model_versions'],['gemini-3.7-flash'])
            allowlist=sdk.core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json')
            self.assertEqual(calls,[r['initial'] for r in allowlist])
            report=(directory/sdk.REPORT).read_text(encoding='utf-8')
            self.assertIn('not verified',sdk.core.read_json(directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json')['model_claim'])
            self.assertIn('Prior gateway validation calls = 4',report)
            self.assertIn('does not verify the underlying model',report)
            for name,expected in state['output_sha256'].items():
                self.assertEqual(sdk.core.file_sha(directory/name),expected)
            with zipfile.ZipFile(directory/'PILOT_PACKAGE.zip') as archive:
                for name in archive.namelist():
                    self.assertEqual(archive.read(name),(directory/name).read_bytes())
            with self.assertRaises(sdk.core.PilotError):
                sdk.execute(root,directory,call=lambda body:self.fail('one-shot replay'))
            previous.verify(root,directory)


if __name__=='__main__':
    unittest.main()
