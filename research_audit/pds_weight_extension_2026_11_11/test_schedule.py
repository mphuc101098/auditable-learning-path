"""Schedule/stream isolation checks without drawing learners or outcomes."""

import unittest

from simulation_v2.rng import Streams

from schedule import SPLIT_SEEDS, cells, checkpoints, split_fingerprint


class ScheduleTests(unittest.TestCase):
    def test_exact_ten_cells_and_eight_hundred_checkpoints_per_split(self):
        for split in SPLIT_SEEDS:
            self.assertEqual(len(cells(split)), 10)
            keys = {(cell.cell_id, graph, rep) for cell, graph, rep in checkpoints(split)}
            self.assertEqual(len(keys), 800)

    def test_frozen_study_and_splits_have_distinct_streams(self):
        self.assertEqual(len(set((*SPLIT_SEEDS.values(), 20261014))), 3)
        for domain in ("graph_transform", "concept_and_learner", "item_difficulty",
                       "response_uniform", "transition"):
            seeds = {Streams(master).child_seed(domain, 1, 1, 1)
                     for master in (*SPLIT_SEEDS.values(), 20261014)}
            self.assertEqual(len(seeds), 3)
        self.assertNotEqual(split_fingerprint("validation"), split_fingerprint("heldout"))

    def test_split_cell_identifiers_disjoint(self):
        self.assertFalse({cell.cell_id for cell in cells("validation")} &
                         {cell.cell_id for cell in cells("heldout")})


if __name__ == "__main__":
    unittest.main()
