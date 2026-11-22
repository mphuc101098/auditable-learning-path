"""Baseline-only privileged references; no random streams or realised outcomes accepted."""
from simulation_v2.contracts import FullPath, EstimatedMastery, EstimatedWeakSet, PolicyView
from simulation_v2.graph import DecisionGraph
from simulation_v2.policies import full_path
from simulation_v2.learner import true_weak
from simulation_v2.transition import transition

def gm_true(state, graph):
    decision=DecisionGraph(frozenset(state.values), graph.edges if graph else frozenset())
    return full_path('G-M', PolicyView(EstimatedMastery(state.values),EstimatedWeakSet(true_weak(state).concepts),decision))

def expected_step(state, concept, graph, parameters, family, config):
    affected={concept} | (set(graph.children(concept)) if family=='C_TRANSFER' else set())
    return transition(state,concept,graph,parameters,family,{c:0. for c in affected},config)

def oracle_path(baseline, graph, parameters, family, config, budget, width=16):
    if width<1: raise ValueError('beam width must be positive')
    nodes=tuple(sorted(baseline.values)); weak=tuple(sorted(true_weak(baseline).concepts))
    def score(state):
        return sum(state.values[c]-baseline.values[c] for c in weak)/len(weak) if weak else 0.
    beam=[((),baseline)]
    for depth in range(min(budget,len(nodes))):
        candidates=[]
        for path,state in beam:
            for c in nodes:
                if c not in path:
                    after=expected_step(state,c,graph,parameters,family,config)
                    candidates.append((path+(c,),after))
        candidates.sort(key=lambda z:(-score(z[1]),z[0]))
        beam=candidates[:width]
    return FullPath(beam[0][0])
