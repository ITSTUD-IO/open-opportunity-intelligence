"""Source-scoped role grouping while preserving every original posting."""
import json


def group_roles(jobs: list[dict]) -> list[dict]:
    groups = {}
    # Stable ordering also makes representative evidence independent of input order.
    for job in sorted(jobs, key=lambda j: (str(j['id']), json.dumps(j, sort_keys=True, default=str))):
        source, board = str(job['source']), str(job['board'])
        raw = job.get('raw') or {}
        requisition = raw.get('internal_job_id') if source == 'greenhouse' and isinstance(raw, dict) else None
        verified = (isinstance(requisition, (str, int)) and not isinstance(requisition, bool)
                    and str(requisition).strip().isdigit() and int(requisition) > 0)
        key = ('requisition:' + str(int(requisition))) if verified else ('posting:' + str(job['id']))
        scoped = (source, board, key)
        group = groups.setdefault(scoped, {'role_id': ':'.join(scoped), 'deduplication': 'source_requisition' if verified else 'posting_id', 'postings': {}})
        group['postings'].setdefault(str(job['id']), job)
    result = []
    for key, group in sorted(groups.items()):
        postings = list(group['postings'].values())
        locations = set()
        for job in postings:
            if job.get('location'):
                locations.add(str(job['location']))
            raw = job.get('raw') or {}
            for loc in raw.get('secondaryLocations', []) if isinstance(raw, dict) else []:
                value = loc.get('location') if isinstance(loc, dict) else loc
                if isinstance(value, str) and value:
                    locations.add(value)
        result.append({**group, 'postings': postings, 'locations': sorted(locations),
                       'posting_ids': [str(j['id']) for j in postings],
                       'posting_evidence': [{'posting_id': str(j['id']), 'title': j.get('title', ''),
                                             'url': j['url'], 'location': j.get('location', '')} for j in postings]})
    return result
