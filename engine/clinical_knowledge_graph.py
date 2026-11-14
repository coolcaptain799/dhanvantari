"""Step 5.28: bounded graph of supplied medication/evidence relationships."""
from __future__ import annotations
import hashlib,json
class ClinicalGraphError(ValueError): pass

def build_clinical_knowledge_graph(medications,evidence_records):
    if not isinstance(medications,list) or not isinstance(evidence_records,list): raise ClinicalGraphError('medications and evidence_records must be lists.')
    if len(medications)>500 or len(evidence_records)>2000: raise ClinicalGraphError('graph input exceeds limits.')
    nodes=[]; edges=[]; mids=set(); eids=set()
    for m in medications:
        if not isinstance(m,dict) or not isinstance(m.get('medication_id'),str): raise ClinicalGraphError('Each medication requires medication_id.')
        mid=m['medication_id']
        if mid in mids: raise ClinicalGraphError('Medication IDs must be unique.')
        mids.add(mid); nodes.append({'id':'med:'+mid,'type':'medication','label':m.get('display_name') or m.get('active_ingredient') or mid})
    for e in evidence_records:
        if not isinstance(e,dict) or not isinstance(e.get('evidence_id'),str): raise ClinicalGraphError('Each evidence record requires evidence_id.')
        eid=e['evidence_id']
        if eid in eids: raise ClinicalGraphError('Evidence IDs must be unique.')
        eids.add(eid); nodes.append({'id':'evidence:'+eid,'type':'evidence','label':e.get('source') or eid})
    for m in medications:
        for eid in m.get('evidence_ids') or []:
            if eid in eids: edges.append({'from':'med:'+m['medication_id'],'to':'evidence:'+eid,'relationship':'supported_by'})
            else: edges.append({'from':'med:'+m['medication_id'],'to':'evidence:'+str(eid),'relationship':'references_missing_evidence','resolved':False})
    graph={'nodes':nodes,'edges':edges,'node_count':len(nodes),'edge_count':len(edges),'unresolved_edge_count':sum(x.get('resolved') is False for x in edges),'persistence':'not_persisted','limitations':['Graph links only explicit supplied identifiers; it does not infer pharmacological equivalence, interactions or causality.']}
    graph['graph_fingerprint']=hashlib.sha256(json.dumps(graph,sort_keys=True).encode()).hexdigest(); return graph
