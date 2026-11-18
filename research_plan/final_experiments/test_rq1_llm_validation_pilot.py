"""Validation-only revision tests. External API is never used in unit fixtures."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from research_plan.final_experiments import rq1_llm_pilot as core
from research_plan.final_experiments.rq1_llm_validation_pilot import (
    audit_validation, assert_validation_only, retire_test_pilot, revised_protocol,
    load_validation_rows, sample_validation, verify_preserved, prepare_validation,
    execute_validation, write_reports, FAIRNESS,
)

ROOT=Path(__file__).resolve().parents[2]


class ValidationProtocolTests(unittest.TestCase):
    def test_loader_discards_test_train_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'data.csv'
            p.write_text('student_id,skill_id,interaction_order,event_sequence_index,correct,learner_split\n'
                         '1,9,1,1,0,test\n2,9,1,1,1,validation\n3,9,1,1,0,train\n')
            frame=load_validation_rows(p)
            self.assertEqual(frame.student_id.tolist(),[2])
            self.assertEqual(set(frame.learner_split),{'validation'})

    def test_prompt_config_schema_and_request_unchanged(self):
        old=core.read_json(ROOT/'final_research/rq1_llm_baseline/pilot/DIRECT_LLM_PROMPT_FREEZE.json')
        new=revised_protocol(old)
        for key in old:
            if key not in ('version','created_at','protocol_sha256'):
                self.assertEqual(old[key],new[key])
        payload={'history':[{'sequence_order':1,'skill_id':3,'outcome':0}],'target_skill_id':4}
        self.assertEqual(core.make_request_body(old,payload),core.make_request_body(new,payload))
        self.assertEqual(new['source_split'],'validation')
        core.validate_protocol(new)

    def test_retirement_preserves_files_and_rejects_any_executed_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            old=root/'final_research/rq1_llm_baseline/pilot'
            old.mkdir(parents=True)
            core.freeze_json(old/'PILOT_EXECUTION_MANIFEST.json',dict(total_api_calls=0,first_call_at=None,pending_call=None,rows=[]))
            core.freeze_json(old/'PILOT_SAMPLE_FREEZE.json',dict(target_count=91,learner_count=10))
            before={p.name:core.file_sha(p) for p in old.iterdir()}
            record=retire_test_pilot(root)
            self.assertTrue(record['RETIRED_BEFORE_EXECUTION'])
            self.assertEqual(record['LLM_CALLS_ON_SAMPLE'],0)
            self.assertEqual(before,{n:core.file_sha(old/n) for n in before})
            self.assertEqual(record,retire_test_pilot(root))
            data=core.read_json(old/'PILOT_EXECUTION_MANIFEST.json')
            data['total_api_calls']=1
            core.write_json(old/'PILOT_EXECUTION_MANIFEST.json',data)
            with self.assertRaises(core.PilotError):
                retire_test_pilot(root)


class ValidationDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame,cls.audit=audit_validation(ROOT)
        cls.membership=core.read_json(ROOT/'final_research/rq1/split_manifest.json')['learner_ids']

    def test_validation_predictions_reproduce_frozen_validation_loss(self):
        self.assertEqual(len(self.frame),52789)
        self.assertEqual(self.frame.student_id.nunique(),624)
        self.assertAlmostEqual(self.audit['validation_log_loss_reconstructed'],.5642865534210756,places=12)
        self.assertFalse(self.audit['bkt_fitted_or_tuned'])
        self.assertEqual(self.audit['test_prediction_rows_loaded'],0)

    def test_sample_validation_only_deterministic_and_outcome_independent(self):
        sample=sample_validation(self.frame,self.membership)
        assert_validation_only(self.frame,sample,self.membership)
        self.assertEqual(len({r['learner_id'] for r in sample}),10)
        self.assertLessEqual(len(sample),100)
        self.assertEqual(sample,sample_validation(self.frame.sample(frac=1,random_state=4),self.membership))
        other=self.frame.copy()
        other.correct=1-other.correct
        other.bkt_probability=.99
        self.assertEqual([r['target_interaction_id'] for r in sample],
                         [r['target_interaction_id'] for r in sample_validation(other,self.membership)])

    def test_test_frame_or_test_sample_rejected(self):
        sample=sample_validation(self.frame,self.membership)
        bad=self.frame.copy()
        bad.loc[bad.index[0],'learner_split']='test'
        with self.assertRaises(core.PilotError):
            assert_validation_only(bad,sample,self.membership)
        bad_sample=copy.deepcopy(sample)
        bad_sample[0]['learner_id']=self.membership['test'][0]
        with self.assertRaises(core.PilotError):
            assert_validation_only(self.frame,bad_sample,self.membership)

    def test_disallowed_data_never_enters_payload(self):
        sample=sample_validation(self.frame,self.membership)
        for row in sample:
            payload=core.target_payload(self.frame,row)
            self.assertEqual(set(payload),{'history','target_skill_id'})
            self.assertTrue(all(h['sequence_order']<row['target_event_sequence'] for h in payload['history']))
            self.assertEqual(len(payload['history']),row['history_length'])

    def test_integration_reports_remain_validation_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'pilot_validation_v2'
            frame,directory=prepare_validation(ROOT,output=out,retire=False)
            proto=core.read_json(directory/'DIRECT_LLM_PROMPT_FREEZE.json')
            sample=core.read_json(directory/'PILOT_SAMPLE_FREEZE.json')['rows']
            state=core.run_predictions(directory,frame,sample,proto,
                lambda body:dict(text='{"probability_correct":0.6}',input_tokens=12,output_tokens=4,total_tokens=16,latency_ms=1))
            write_reports(ROOT,directory,update_root=False)
            report=(directory/'STEP_12L_RQ1_DIRECT_LLM_BASELINE_PILOT_REPORT.md').read_text()
            self.assertIn(FAIRNESS,report)
            self.assertIn('NEW PILOT SOURCE: VALIDATION',report)
            self.assertIn('FINAL TEST LLM EXPOSURE: 0 learners / 0 interactions',report)
            self.assertTrue((directory/'PILOT_PACKAGE.zip').is_file())
            self.assertEqual(state['status'],'PASS')
            verify_preserved(ROOT,directory)
            with self.assertRaises(core.PilotError):
                execute_validation(ROOT,directory,call=lambda body:self.fail('must not call API'))


if __name__=='__main__':
    unittest.main()
