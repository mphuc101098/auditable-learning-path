"""Pilot tests use fabricated unit fixtures only, never research output fallbacks."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

import pandas as pd

from research_plan.final_experiments.rq1_llm_pilot import (
    PilotError, audit_assets, build_input, select_sample, parse_probability,
    pair_metrics, freeze_json, validate_input, make_request_body, freeze_protocol,
    run_predictions, validate_protocol, configuration,
    provider_call, NoRedirect, prepare, verify_bindings,
)
from research_plan.final_experiments.rq1_llm_pilot_report import write_reports

ROOT = Path(__file__).resolve().parents[2]


def fixture():
    return pd.DataFrame([
        dict(student_id=7, skill_id=1, interaction_order=1, event_sequence_index=1, correct=0, bkt_probability=.2),
        dict(student_id=7, skill_id=2, interaction_order=2, event_sequence_index=1, correct=0, bkt_probability=.3),
        dict(student_id=7, skill_id=1, interaction_order=3, event_sequence_index=2, correct=1, bkt_probability=.4),
        dict(student_id=7, skill_id=2, interaction_order=4, event_sequence_index=3, correct=0, bkt_probability=.5),
    ])


class ContractTests(unittest.TestCase):
    def test_history_excludes_cotag_current_and_future(self):
        frame = fixture()
        first = build_input(frame, frame.iloc[1])
        self.assertEqual(first['history'], [])
        data = build_input(frame, frame.iloc[2])
        self.assertEqual(len(data['history']), 2)
        self.assertEqual(data['history'][0]['sequence_order'], data['history'][1]['sequence_order'])
        self.assertEqual(set(data), {'history', 'target_skill_id'})

    def test_target_and_future_label_mutations_do_not_change_input(self):
        frame = fixture()
        expected = build_input(frame, frame.iloc[2])
        mutated = frame.copy()
        mutated.loc[2:, 'correct'] = 1-mutated.loc[2:, 'correct']
        mutated['bkt_probability'] = .99
        self.assertEqual(expected, build_input(mutated, mutated.iloc[2]))

    def test_input_rejects_extra_keys_and_disordered_history(self):
        data = build_input(fixture(), fixture().iloc[-1])
        for key in ['actual_outcome', 'question_text', 'bkt_probability', 'graph']:
            invalid = copy.deepcopy(data)
            invalid[key] = 1
            with self.assertRaises(PilotError):
                validate_input(invalid)
        data['history'].reverse()
        with self.assertRaises(PilotError):
            validate_input(data)

    def test_strict_probability_validation(self):
        for value in [0, .73, 1]:
            self.assertEqual(parse_probability(json.dumps({'probability_correct':value})), value)
        for text in ['{"probability_correct":true}', '{"probability_correct":".5"}',
                     '{"probability_correct":NaN}', '{"probability_correct":1.2}',
                     '{"probability_correct":-0.1}', '{"probability_correct":.2}',
                     '{"probability_correct":0.5,"explanation":"x"}',
                     '{"probability_correct":0.5,"probability_correct":0.8}',
                     '```json\n{"probability_correct":0.5}\n```']:
            with self.subTest(text=text), self.assertRaises(PilotError):
                parse_probability(text)

    def test_freeze_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'freeze.json'
            freeze_json(p, {'a':1})
            with self.assertRaises(PilotError):
                freeze_json(p, {'a':2})

    def test_pairing_filters_both_models_identically(self):
        rows = [dict(actual_outcome=0, frozen_bkt_probability=.2, llm_probability=.3),
                dict(actual_outcome=1, frozen_bkt_probability=.8, llm_probability=.7),
                dict(actual_outcome=1, frozen_bkt_probability=.9, llm_probability=None)]
        result = pair_metrics(rows)
        self.assertEqual(result[0]['paired_n'], 2)
        brier = next(row for row in result if row['metric']=='brier')
        self.assertAlmostEqual(brier['bkt'], .04)
        self.assertAlmostEqual(brier['llm'], .09)
        self.assertAlmostEqual(brier['llm_minus_bkt'], .05)

    def test_request_only_uses_allowlisted_input_and_repair(self):
        cfg = dict(model='fixture', provider_hostname='example.org', temperature=0, top_p=1, max_output_tokens=512)
        protocol = freeze_protocol(cfg)
        body = make_request_body(protocol, build_input(fixture(), fixture().iloc[-1]), retry=True)
        self.assertNotIn('actual_outcome', json.dumps(body))
        self.assertEqual(body['generationConfig']['temperature'],0)
        self.assertIn('violated', body['contents'][0]['parts'][0]['text'])

    def test_configuration_missing_and_malformed_are_blocked(self):
        with self.assertRaises(PilotError):
            configuration({})
        for url in ['http://example.org', 'https://user:[redacted-contact]', 'https://example.org?key=x']:
            with self.assertRaises(PilotError):
                configuration(dict(RQ1_LLM_API_KEY='unit-key', RQ1_LLM_MODEL='fixture', RQ1_LLM_BASE_URL=url))


class FrozenArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame, cls.audit = audit_assets(ROOT)

    def test_frozen_matching_and_selection(self):
        self.assertEqual(len(self.frame),47921)
        self.assertEqual(self.frame.student_id.nunique(),625)
        a = select_sample(self.frame)
        b = select_sample(self.frame.sample(frac=1, random_state=3))
        self.assertEqual(a,b)
        self.assertEqual(len(a),91)
        self.assertEqual(len({r['learner_id'] for r in a}),10)

    def test_sample_is_independent_of_outcomes_and_predictions(self):
        other = self.frame.copy()
        other['correct'] = 1-other.correct
        other['bkt_probability'] = 1-other.bkt_probability
        self.assertEqual([r['target_interaction_id'] for r in select_sample(self.frame)],
                         [r['target_interaction_id'] for r in select_sample(other)])


class ExecutionTests(unittest.TestCase):
    def setup_run(self, directory):
        frame = fixture()
        sample = select_sample(frame, learner_count=1, per_learner=2)
        config = dict(model='fixture', provider_hostname='example.org', temperature=0, top_p=1, max_output_tokens=512)
        protocol = freeze_protocol(config)
        freeze_json(directory/'DIRECT_LLM_PROMPT_FREEZE.json',protocol)
        freeze_json(directory/'PILOT_SAMPLE_FREEZE.json',{'rows':sample})
        return frame, sample, protocol

    def test_schema_retry_no_repeated_completed_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            frame,sample,protocol=self.setup_run(directory)
            replies=iter(['bad','{"probability_correct":0.3}','{"probability_correct":0.8}'])
            def call(body):
                return dict(text=next(replies), input_tokens=11, output_tokens=5, total_tokens=16, latency_ms=1)
            state=run_predictions(directory, frame, sample, protocol, call)
            self.assertEqual(state['status'],'PASS')
            self.assertEqual(state['total_api_calls'],3)
            self.assertEqual(state['retry_targets'],1)
            with self.assertRaises(PilotError):
                run_predictions(directory,frame,sample,protocol,call)

    def test_persistent_invalid_stops_immediately(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            frame,sample,protocol=self.setup_run(directory)
            state=run_predictions(directory,frame,sample,protocol,lambda body:dict(text='bad',latency_ms=1))
            self.assertEqual(state['status'],'PARTIAL')
            self.assertEqual(state['reason'],'INVALID_RATE_EXCEEDS_10_PERCENT')
            self.assertEqual(state['total_api_calls'],2)

    def test_transport_failure_no_retry_and_no_secret_error_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            frame,sample,protocol=self.setup_run(directory)
            def call(body):
                raise RuntimeError('never-record-this-secret')
            state=run_predictions(directory,frame,sample,protocol,call)
            self.assertEqual(state['status'],'BLOCKED')
            self.assertEqual(state['total_api_calls'],1)
            self.assertNotIn('never-record',json.dumps(state))

    def test_prompt_tamper_fails_before_call(self):
        p=freeze_protocol(dict(model='fixture',provider_hostname='example.org',temperature=0,top_p=1,max_output_tokens=512))
        p['system_prompt']+=' change'
        with self.assertRaises(PilotError):
            validate_protocol(p)

    def test_provider_boundary_and_credential_redaction(self):
        raw=dict(candidates=[{'content':{'parts':[{'text':'hidden','thought':True},
                          {'text':'fixture-key'}]},'finishReason':'STOP'}],
                 usageMetadata={'promptTokenCount':10,'candidatesTokenCount':5,'totalTokenCount':15})
        context=MagicMock()
        context.__enter__.return_value.read.return_value=json.dumps(raw).encode()
        opener=MagicMock()
        opener.open.return_value=context
        with patch('research_plan.final_experiments.rq1_llm_pilot.urllib.request.build_opener',return_value=opener):
            result=provider_call({'safe':'input'},{'model':'fixture'},'fixture-key','https://example.org')
        req=opener.open.call_args.args[0]
        self.assertNotIn('fixture-key',req.full_url)
        self.assertEqual(req.get_header('X-goog-api-key'),'fixture-key')
        self.assertEqual(result['text'],'[REDACTED]')
        self.assertEqual(result['input_tokens'],10)
        with self.assertRaises(PilotError):
            NoRedirect().redirect_request(None,None,302,'',{},'https://other.example')

    def test_prepare_execute_report_round_trip_and_hash_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/'research_plan/final_experiments'
            src.mkdir(parents=True)
            for name in ['rq1_llm_pilot.py','rq1_llm_pilot_report.py']:
                (src/name).write_text('unit fixture',encoding='utf-8')
            audit=dict(dataset_sha256='fixture',frozen_bkt_predictions_sha256='fixture',frozen_asset_snapshot={})
            env=dict(RQ1_LLM_API_KEY='fixture-key',RQ1_LLM_MODEL='fixture',RQ1_LLM_BASE_URL='https://example.org')
            with patch('research_plan.final_experiments.rq1_llm_pilot.audit_assets',return_value=(fixture(),audit)),patch.dict('os.environ',env):
                frame,directory=prepare(root)
                self.assertEqual(prepare(root)[1],directory)
            sample=json.loads((directory/'PILOT_SAMPLE_FREEZE.json').read_text())['rows']
            protocol=json.loads((directory/'DIRECT_LLM_PROMPT_FREEZE.json').read_text())
            run_predictions(directory,frame,sample,protocol,lambda body:dict(text='{"probability_correct":0.7}',input_tokens=10,output_tokens=4,total_tokens=14,latency_ms=2))
            write_reports(root,directory)
            self.assertTrue((directory/'PILOT_PACKAGE.zip').is_file())
            self.assertIn('Status: PASS',(directory/'PILOT_RESULTS.md').read_text())
            self.assertIn('DRAFT ONLY',(root/'NEXT_REQUEST_DRAFT.md').read_text())
            verify_bindings(root,directory)
            (directory/'PILOT_SAMPLE_FREEZE.csv').write_text('tampered')
            with self.assertRaises(PilotError):
                verify_bindings(root,directory)


if __name__ == '__main__':
    unittest.main()
