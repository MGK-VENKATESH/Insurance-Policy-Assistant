"""Edition-local topic graph. Never infer a rider's parent from its title alone."""
from retrieval.graph import connect
from corpus import read,write
import live_corpus as live
from pathlib import Path
import json,re,random
R=Path('eval/v2')
# Relations classify a mention. They do not assert eligibility.
rules={
 'EXCLUDES':('Exclusion',r'excluded|exclusion|not covered|not payable|not liable'),
 'HAS_WAITING_PERIOD':('WaitingPeriod',r'waiting period|excl0[123]\b'),
 'DEFINES':('Definition',r'\bmeans\b|defined as'),
 'SUBJECT_TO':('Condition',r'subject to|provided that|condition'),
 'COVERS':('Coverage',r'\bcover(?:age|ed)?\b|reimburse'),
 'HAS_BENEFIT':('Benefit',r'benefit|sum assured|payable'),
 'REQUIRES':('ClaimRequirement',r'claim form|proof of|notice of claim|intimation'),
 'MENTIONS':('Treatment',r'diagnostic|treatment|dental|surgery|hospitali[sz]ation')}
def extract(p):
    # Sample first occurrences across topics and relation families, bounded by edition.
    seen=set();out=[]
    for u in live.load(p)['units']:
        s=u['text'].lower()
        for rel,(typ,pattern) in rules.items():
            match=re.search(pattern,s)
            if not match:continue
            term=next((t for t in ['pre-existing','diagnostic','grace period','free look','revival','accident','death','surrender','nomination','ambulance','injury','hospitalisation','claim','loss','premium','damage','fire','liability','waiting period','disease','insured'] if t in s),match[0])
            if (rel,term) in seen or sum(a==rel for a,b in seen)>=5:continue
            seen.add((rel,term))
            out.append(dict(snapshot=live.snap,policy=p,id=u['id'],page=u['page'],term=term,rel=rel,type=typ,entity=p+':'+typ+':'+term,review='pending',text=u['text']))
    return out
def traverse(db,p,words):
    if p not in live.policies:raise KeyError(p)
    return [r['id'] for r in db.execute_query("""MATCH (:ReleaseItem {key:$key})-[:HAS_CLAUSE]->(c)-[e]->(t:ReleaseItem)
    WHERE any(w IN $words WHERE t.name CONTAINS w)
    RETURN c.source AS id, count(DISTINCT t) AS score ORDER BY score DESC,id LIMIT 3""",key=live.snap+':'+p,words=words,routing_='r').records]
def build():
    edges=[];relations=[];s=live.snap
    def add(a,b,rel,source):
        relations.append(dict(a=s+':'+a[0],b=s+':'+b[0],ta=a[1],tb=b[1],na=a[2],nb=b[2],rel=rel,source=source))
    for p,r in live.policies.items():
        org=(r['insurer_id'],'Insurer',r['insurer'])
        product=(org[0]+':'+(r['uin'] if (r['uin'] or '').startswith('IRDAN') else re.sub(r'V\d+$','',r['uin'] or p)),'Rider' if r['kind']=='rider' else 'Policy',r['name'])
        version=(p,'Edition',r['uin'] or p)
        add(org,('sector:'+r['sector'],'Sector',r['sector']),'IN_SECTOR',p)
        add(org,product,'OFFERS',p);add(product,version,'HAS_VERSION',p)
        add(version,('category:'+r['category'],'Category',r['category']),'BELONGS_TO',p)
        for e in extract(p):
            c=(e['id'],'Clause',e['id'])
            add(version,c,'HAS_CLAUSE',e['id'])
            add(c,(e['entity'],e['type'],e['term']),e['rel'],e['id']);edges.append(e)
    with connect() as db:
        db.execute_query('CREATE CONSTRAINT release_key IF NOT EXISTS FOR (n:ReleaseItem) REQUIRE n.key IS UNIQUE')
        for rel in sorted(set(x['rel'] for x in relations)):
            batch=[x for x in relations if x['rel']==rel]
            for i in range(0,len(batch),750):
                # Only constant relation names from the schema enter the query.
                db.execute_query("""UNWIND $rows AS x
                MERGE (a:ReleaseItem {key:x.a}) SET a.kind=x.ta,a.name=x.na,a.snap=$s
                MERGE (b:ReleaseItem {key:x.b}) SET b.kind=x.tb,b.name=x.nb,b.snap=$s
                MERGE (a)-[e:"""+rel+""" {source:x.source}]->(b)
                FOREACH (_ IN CASE WHEN x.tb='Clause' THEN [1] ELSE [] END | SET b.source=x.source)""",rows=batch[i:i+750],s=s)
        stats={}
        for label,where,params in [('historical','WHERE NOT n:ReleaseItem',{}),('current','WHERE n.snap=$s',dict(s=s))]:
            stats[label]=dict(db.execute_query('MATCH (n) '+where+' OPTIONAL MATCH (n)-[e]->() RETURN count(DISTINCT n) AS nodes,count(e) AS edges',**params).records[0])
        stats.update(snapshot=s,mentions=len(edges),documents=len(set(e['policy'] for e in edges)))
        (R/'graph.json').write_text(json.dumps(stats,indent=2));print(stats)
    write(R/'triples.jsonl',edges)
    rng=random.Random(13)
    write(R/'review-graph.jsonl',[dict(e,valid=None,missed_relations=None) for e in rng.sample(edges,100)])
    # Sample from all spans too, so annotators can identify false negatives.
    write(R/'review-spans.jsonl',[dict(rng.choice(live.load(p)['units']),relations=None) for p in live.policies])
if __name__=='__main__':build()
