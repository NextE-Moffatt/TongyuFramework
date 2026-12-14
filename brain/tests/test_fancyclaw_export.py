import json
import unittest

from tongyu_brain.fancyclaw_export import assigned_day, convert


def record(kind, data, account='account-a', version=1):
    return {'schema_version': version, 'account_id': account, 'record_type': kind, 'data': data}


def trace(key, kind, when='2026-12-10T17:00:00+00:00', **kwargs):
    return record('trace', {'id': key, 'kind': kind, 'timestamp': when,
                           'status': kwargs.pop('status', 'ok'), **kwargs})


class FancyClawExportTests(unittest.TestCase):
    def fixture(self):
        rows = []
        for i in (1, 2):
            rid = 'request-' + str(i)
            when = '2026-12-10T17:0' + str(i) + ':00+00:00'
            rows += [record('interaction_input', {'request_id': rid, 'session_id': 's',
                        'message': 'input', 'created_at': when}),
                     record('interaction_output', {'request_id': rid, 'session_id': 's',
                        'answer': 'output', 'finish_reason': 'stop', 'created_at': when}),
                     record('interaction_turn', {'request_id': rid, 'session_id': 's',
                        'user_text': 'question-' + str(i), 'assistant_text': 'answer-' + str(i),
                        'created_at': when}),
                     trace(i, 'chat.completed', when, request_id=rid, session_id='s',
                           details=json.dumps({'model': 'model', 'finish_reason': 'stop',
                               'latency_ms': 10, 'usage': {'prompt_tokens': 10, 'completion_tokens': 5,
                                   'total_tokens': 15, 'prompt_tokens_details': {'cached_tokens': 0}}}))]
        return rows

    def test_v1_deduplicates_record_views_and_keeps_session_in_one_split(self):
        tables, report, _, _ = convert(self.fixture(), 'snapshot')
        samples = tables['gold.ds_train_samples_v1'] + tables['gold.ds_test_samples_v1']
        self.assertEqual(len(samples), 2)
        self.assertEqual(len({s['sample_id'] for s in samples}), 2)
        self.assertEqual(len({s['split'] for s in samples}), 1)
        self.assertEqual([len(json.loads(s['messages'])) for s in samples], [2, 4])
        self.assertEqual(json.loads(samples[1]['loss_scope']), [0, 1, 0, 1])
        self.assertEqual(json.loads(samples[1]['reasoning_content']), [None, None])
        self.assertEqual(report['source_records'], 8)
        self.assertEqual(len(tables['ops.ds_run_facts_v1']), 2)
        self.assertEqual(report['output_rows']['eval.ds_judge_scores_v1'], 0)

    def test_timezone_unknowns_and_measured_zero_are_preserved(self):
        self.assertEqual(assigned_day('2026-12-10T15:59:59Z'), '2026-12-10')
        self.assertEqual(assigned_day('2026-12-10T16:00:00Z'), '2026-12-11')
        with self.assertRaises(ValueError):
            assigned_day('2026-12-10T16:00:00')
        tables, _, _, _ = convert(self.fixture(), 'snapshot')
        fact = tables['ops.ds_run_facts_v1'][0]
        self.assertEqual(fact['cache_read_tokens'], 0)
        self.assertEqual(fact['cache_hit_rate'], 0)
        for column in ('cache_creation_tokens', 'cost_usd', 'cost_units', 'team_name', 'judge_score'):
            self.assertIsNone(fact[column])
        self.assertEqual(tables['ops.ds_run_metrics_v1'][0]['four_quantity_status'], 'not_collected')
        self.assertIsNone(tables['ops.ds_run_metrics_v1'][0]['lag'])

    def test_failed_attempts_are_counted_and_missing_usage_does_not_become_zero(self):
        rows = self.fixture() + [trace(3, 'model.failed', task_id='t', agent_id='reviewer',
                        status='failed', details={'finish_reason': 'length', 'error_type': 'IncompleteModelResult'})]
        tables, _, _, lineage = convert(rows, 'snapshot')
        self.assertEqual(len(tables['ops.ds_run_facts_v1']), 3)
        self.assertEqual(sum(x['success_flag'] is False for x in tables['ops.ds_run_facts_v1']), 1)
        self.assertEqual(len(lineage), 3)
        self.assertIsNone(tables['ops.ds_run_metrics_v1'][0]['total_tokens'])

    def test_mixed_accounts_are_rejected(self):
        rows = self.fixture()
        rows[-1]['account_id'] = 'account-b'
        with self.assertRaisesRegex(ValueError, 'mixed accounts'):
            convert(rows, 'snapshot')

    def test_evaluation_provenance_excludes_entire_session(self):
        rows = self.fixture() + [trace(3, 'eval.task', session_id='s', details={'eval_task_id': 'e'})]
        tables, report, _, _ = convert(rows, 'snapshot')
        self.assertEqual(tables['gold.ds_train_samples_v1'], [])
        self.assertEqual(tables['gold.ds_test_samples_v1'], [])
        self.assertEqual(report['exclusions']['evaluation_provenance'], 2)

    def test_ids_are_stable_but_lineage_records_snapshot(self):
        first, _, _, _ = convert(self.fixture(), 'snapshot-a')
        second, _, _, _ = convert(self.fixture(), 'snapshot-b')
        a = first['gold.ds_train_samples_v1'] + first['gold.ds_test_samples_v1']
        b = second['gold.ds_train_samples_v1'] + second['gold.ds_test_samples_v1']
        self.assertEqual([x['sample_id'] for x in a], [x['sample_id'] for x in b])
        self.assertEqual(a[0]['frozen_snapshot_id'], 'snapshot-a')
        self.assertEqual(b[0]['frozen_snapshot_id'], 'snapshot-b')

    def test_task_reconstruction_is_identified_and_secrets_are_redacted(self):
        rows = [record('task', {'id': 't', 'instruction': 'password=secret-example',
                    'status': 'succeeded', 'result': 'Done', 'plan': None,
                    'created_at': '2026-12-10T17:00:00Z', 'updated_at': '2026-12-10T17:01:00Z'}),
                trace(1, 'task.succeeded', task_id='t', details={})]
        tables, _, source, _ = convert(rows, 'snapshot')
        sample = (tables['gold.ds_train_samples_v1'] + tables['gold.ds_test_samples_v1'])[0]
        self.assertIsNone(sample['session_id'])
        self.assertFalse(json.loads(sample['lineage'])['provider_prompt_complete'])
        self.assertNotIn('secret-example', sample['messages'])
        self.assertNotIn('secret-example', json.dumps(source))


if __name__ == '__main__':
    unittest.main()
