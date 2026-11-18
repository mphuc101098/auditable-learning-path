"""One original-grid cell with a deliberately small learner count."""
import json
from simulation_v2.gate_p_preflight import GRAPH_FILE, GRAPH_SHA
from simulation_v2.graph import load_decision_graph
from simulation_v2.rng import Streams
from research_audit.reviewer12_ext2_2026_11_13.producer import Cell, Profile, produce_checkpoint


def main():
    graph = load_decision_graph(GRAPH_FILE, GRAPH_SHA)
    result = produce_checkpoint(Profile('SMOKE'), Cell('V2-001', 'A0', 'NONE', 5),
                                1, 1, graph, None, Streams(20261014), learners=2)
    print(json.dumps({
        'cell': result['cell_id'], 'learners': len(result['traces']),
        'seed': result['master_seed'], 'smoke_only': True,
        'primary': [{name: value['record']['primary']
                     for name, value in trace['policies'].items()}
                    for trace in result['traces']],
    }, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
