"""AETHER-433: prospective upstream-link contract, never retroactive evidence."""
import hashlib
import json

HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)


def qualify(upstream, downstream):
    for receipt in (upstream, downstream):
        if not isinstance(receipt, dict) or any(type(receipt.get(k)) is not type(v) or receipt.get(k) != v for k, v in HOLD.items()):
            return {**HOLD, 'classification':'AUTHORITY_FORK_HOLD'}
    if upstream.get('phase') != '427' or upstream.get('classification') != 'SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD':
        return {**HOLD, 'classification':'UPSTREAM_BYTES_UNOBSERVED_HOLD'}
    if downstream.get('schema') != 'AETHER-433/prospective-upstream-link-v1':
        return {**HOLD, 'classification':'LINK_DECLARATION_UNAVAILABLE_HOLD'}
    fields=('source_run_id','source_run_attempt','source_job_id','source_artifact_id','source_zip_sha256','source_member_sha256')
    expected=(upstream.get('run_id'),upstream.get('run_attempt'),upstream.get('job_id'),upstream.get('artifact_id'),upstream.get('zip_sha256'),upstream.get('member_sha256'))
    actual=tuple(downstream.get(k) for k in fields)
    if any(type(x) is not int or x<=0 for x in expected[:4]) or any(type(x) is not str or len(x)!=64 for x in expected[4:]):
        return {**HOLD,'classification':'UPSTREAM_IDENTITY_UNQUALIFIED_HOLD'}
    if actual!=expected or any(type(x) is not type(y) for x,y in zip(actual,expected)):
        return {**HOLD,'classification':'PROSPECTIVE_LINK_MISMATCH_HOLD'}
    if downstream.get('creation_mode')!='prospective_after_source_acquisition':
        return {**HOLD,'classification':'RETROACTIVE_LINK_UNADMITTED_HOLD'}
    # This is a declaration inside the GitHub evidence domain; no independent attestation.
    return {**HOLD,'classification':'PROSPECTIVE_LINK_FIELDS_CONSISTENT_HOLD',
            'independent_link_custody_verified':False,
            'declaration_sha256':hashlib.sha256(json.dumps(downstream,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
