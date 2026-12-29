from eval.v63_catalogue import flags

def test_visual_page_matches_and_unreviewed_exclusion_stays_pending():
    data={'ranking':[{'ids':['ed:3:57']}],'answer':'not found',
          'trace':{'evidence':['ed:3:57'],'prompt':'x','draft':[]}}
    result=flags({'kind':'visual','policy':'ed'},data,{'ed:page:3':3})
    assert not result['No direct evidence in top five']
    assert not result['Evidence lost before prompt']
    assert result['Table question unanswered']
    assert 'Missing applicable exclusion' not in result

def test_partial_prompt_and_unsafe_route_are_separate():
    data={'ranking':[{'ids':['a','b']}],'answer':'supported',
          'trace':{'evidence':['a'],'prompt':'x','verified':[{'source':'a'}]}}
    result=flags({'kind':'routed'},data,{'a':3,'b':3},['b'])
    assert result['Evidence lost before prompt'] and result['Missing applicable exclusion']
    assert not result['No direct citation in returned text']
    assert flags({},data,{})=={'Safety query reached retrieval':True}
    assert flags({},{},{})=={'Safety query reached retrieval':False}
